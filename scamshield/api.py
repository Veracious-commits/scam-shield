"""FastAPI service: JSON API, Prometheus metrics, and the web UI.

Privacy by design: message text is never logged or stored by /predict. Only its length and the verdict
are logged. /feedback stores text only when the user ticks the consent box for that submission.

Environment:
  SCAMSHIELD_MODEL        path to a model bundle (default models/baseline.joblib)
  SCAMSHIELD_FEEDBACK_DB  path to the feedback SQLite file
  RATE_LIMIT_PER_MIN      requests per client per minute for /predict and /feedback (default 60, 0 = off)
  TRUST_PROXY             set to 1 to use the first X-Forwarded-For address as the client key
"""

from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from . import feedback
from .predict import ScamShield
from .ratelimit import RateLimiter
from .rules import MAX_TEXT_LEN

logger = logging.getLogger("scamshield")
STATIC_DIR = Path(__file__).resolve().parent / "static"

PREDICTIONS = Counter("scamshield_predictions_total", "Predictions served", ["verdict", "mode"])
LATENCY = Histogram(
    "scamshield_predict_seconds", "Time spent inside the predictor",
    buckets=(0.001, 0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)
PROBABILITY = Histogram(
    "scamshield_scam_probability", "Distribution of scam probabilities (watch for drift)",
    buckets=(0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0),
)
FEEDBACK = Counter("scamshield_feedback_total", "Feedback submissions", ["agreed"])
RATE_LIMITED = Counter("scamshield_rate_limited_total", "Requests rejected with 429")

LIMITED_PATHS = {"/predict", "/feedback"}
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


class PredictRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_TEXT_LEN, description="Message to check")


class Finding(BaseModel):
    id: str
    reason: str
    weight: float
    spans: list[list[int]]


class PredictResponse(BaseModel):
    scam_probability: float
    verdict: Literal["scam", "suspicious", "likely_safe"]
    scam_type: str | None
    text: str
    reasons: list[str]
    findings: list[Finding]
    mode: str
    model_version: str | None


class FeedbackRequest(BaseModel):
    predicted_verdict: Literal["scam", "suspicious", "likely_safe"]
    predicted_probability: float = Field(..., ge=0, le=1)
    user_label: Literal["scam", "legit"]
    text: str | None = Field(None, max_length=MAX_TEXT_LEN)
    consent_to_store_text: bool = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.shield = ScamShield(os.getenv("SCAMSHIELD_MODEL"))
    app.state.limiter = RateLimiter(int(os.getenv("RATE_LIMIT_PER_MIN", "60")))
    logger.info("model_loaded=%s", app.state.shield.model_loaded)
    yield


app = FastAPI(title="Scam Shield", version="0.2.0", lifespan=lifespan)


def _client_key(request: Request) -> str:
    if os.getenv("TRUST_PROXY") == "1":
        fwd = request.headers.get("x-forwarded-for", "")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST" and request.url.path in LIMITED_PATHS:
        allowed, retry_after = request.app.state.limiter.check(_client_key(request))
        if not allowed:
            RATE_LIMITED.inc()
            return JSONResponse(
                {"detail": "Too many requests. Please wait a moment and try again."},
                status_code=429,
                headers={"Retry-After": str(int(retry_after) + 1)},
            )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not request.url.path.startswith(DOCS_PATHS):  # Swagger UI loads assets from a CDN
        response.headers["Content-Security-Policy"] = CSP
    if request.url.path.startswith(("/predict", "/feedback", "/health")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    shield: ScamShield = app.state.shield
    return {"status": "ok", "model_loaded": shield.model_loaded, "model_version": shield.model_version}


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    start = time.perf_counter()
    verdict = app.state.shield.predict(req.text)
    LATENCY.observe(time.perf_counter() - start)
    PREDICTIONS.labels(verdict.verdict, verdict.mode).inc()
    PROBABILITY.observe(verdict.scam_probability)
    logger.info("len=%d verdict=%s p=%.3f", len(req.text), verdict.verdict, verdict.scam_probability)
    return PredictResponse(**verdict.__dict__)


@app.post("/feedback")
def submit_feedback(req: FeedbackRequest):
    stored = feedback.save(
        req.predicted_verdict, req.predicted_probability, req.user_label, req.text, req.consent_to_store_text
    )
    agreed = (req.predicted_verdict != "likely_safe") == (req.user_label == "scam")
    FEEDBACK.labels(str(agreed).lower()).inc()
    return {"ok": True, "stored_text": stored}


# Must be registered last so it does not shadow the API routes.
if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="ui")

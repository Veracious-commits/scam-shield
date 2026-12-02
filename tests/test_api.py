import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scamshield.api import app
from scamshield.predict import DEFAULT_MODEL_PATH

SCAM = "Dear customer, your SBI account will be blocked today. Update KYC at sbi-kyc-update.xyz/login and share OTP"
LEGIT = "Hey, are we still meeting for lunch tomorrow?"


@pytest.fixture()
def rules_only_client(monkeypatch):
    monkeypatch.setenv("SCAMSHIELD_MODEL", "/nonexistent/model.joblib")
    with TestClient(app) as c:
        yield c


def test_health_without_model(rules_only_client):
    body = rules_only_client.get("/health").json()
    assert body == {"status": "ok", "model_loaded": False, "model_version": None}


def test_rules_only_mode_still_flags_scam(rules_only_client):
    r = rules_only_client.post("/predict", json={"text": SCAM})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "rules_only"
    assert body["verdict"] in {"scam", "suspicious"}
    assert body["reasons"]


def test_legit_message_is_likely_safe(rules_only_client):
    body = rules_only_client.post("/predict", json={"text": LEGIT}).json()
    assert body["verdict"] == "likely_safe"
    assert body["scam_type"] is None


@pytest.mark.parametrize("payload", [{}, {"text": ""}, {"text": "x" * 2001}, {"text": 5}])
def test_invalid_input_is_rejected(rules_only_client, payload):
    assert rules_only_client.post("/predict", json=payload).status_code == 422


def test_message_text_is_never_logged(rules_only_client, caplog):
    secret = "my-secret-marker-9137 share otp"
    with caplog.at_level(logging.INFO, logger="scamshield"):
        rules_only_client.post("/predict", json={"text": secret})
    assert "my-secret-marker-9137" not in caplog.text


@pytest.mark.skipif(not Path(DEFAULT_MODEL_PATH).exists(), reason="run `make train` first")
def test_hybrid_mode_with_trained_model(monkeypatch):
    monkeypatch.delenv("SCAMSHIELD_MODEL", raising=False)
    with TestClient(app) as c:
        assert c.get("/health").json()["model_loaded"] is True
        body = c.post("/predict", json={"text": SCAM}).json()
        assert body["mode"] == "hybrid"
        assert body["verdict"] == "scam"


# ---- v0.2: findings/highlights, rate limiting, feedback, headers, UI, metrics ----

def test_findings_spans_point_at_the_marked_words(rules_only_client):
    text = "Cashback of Rs 499 is waiting. Enter your UPI PIN to receive it."
    body = rules_only_client.post("/predict", json={"text": text}).json()
    assert body["text"] == text
    marked = {body["text"][a:b] for f in body["findings"] for a, b in f["spans"]}
    assert {"PIN", "receive"} <= marked
    assert all(0 <= a < b <= len(text) for f in body["findings"] for a, b in f["spans"])


def test_spans_are_relative_to_normalised_text(rules_only_client):
    body = rules_only_client.post("/predict", json={"text": "You  are\n\nunder   digital arrest."}).json()
    assert body["text"] == "You are under digital arrest."
    assert any(body["text"][a:b].lower() == "digital arrest" for f in body["findings"] for a, b in f["spans"])


def test_rate_limit_returns_429_with_retry_after(monkeypatch):
    monkeypatch.setenv("SCAMSHIELD_MODEL", "/nonexistent/model.joblib")
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "3")
    with TestClient(app) as c:
        codes = [c.post("/predict", json={"text": LEGIT}).status_code for _ in range(5)]
        assert codes == [200, 200, 200, 429, 429]
        blocked = c.post("/predict", json={"text": LEGIT})
        assert int(blocked.headers["Retry-After"]) >= 1
        assert c.get("/health").status_code == 200  # health is never limited


def test_security_headers_and_no_store(rules_only_client):
    r = rules_only_client.post("/predict", json={"text": LEGIT})
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["cache-control"] == "no-store"


def test_ui_is_served_and_self_contained(rules_only_client):
    page = rules_only_client.get("/")
    assert page.status_code == 200 and "Scam Shield" in page.text
    for external in ("http://", "https://fonts.", "cdn."):
        # only the cybercrime.gov.in link may be external
        assert external not in page.text.replace("https://cybercrime.gov.in", "")
    assert rules_only_client.get("/app.js").status_code == 200
    assert rules_only_client.get("/fonts/atkinson-400.woff2").status_code == 200


def test_feedback_without_consent_keeps_no_text(rules_only_client, monkeypatch, tmp_path):
    import sqlite3
    db = tmp_path / "fb.db"
    monkeypatch.setenv("SCAMSHIELD_FEEDBACK_DB", str(db))
    payload = {"predicted_verdict": "scam", "predicted_probability": 0.9, "user_label": "legit", "text": "private words"}
    r = rules_only_client.post("/feedback", json=payload)
    assert r.json() == {"ok": True, "stored_text": False}
    assert sqlite3.connect(db).execute("SELECT text FROM feedback").fetchall() == [(None,)]


def test_feedback_with_consent_stores_text(rules_only_client, monkeypatch, tmp_path):
    monkeypatch.setenv("SCAMSHIELD_FEEDBACK_DB", str(tmp_path / "fb.db"))
    payload = {"predicted_verdict": "scam", "predicted_probability": 0.9, "user_label": "scam",
               "text": "share your otp", "consent_to_store_text": True}
    assert rules_only_client.post("/feedback", json=payload).json()["stored_text"] is True


@pytest.mark.parametrize("bad", [
    {"predicted_verdict": "maybe", "predicted_probability": 0.5, "user_label": "scam"},
    {"predicted_verdict": "scam", "predicted_probability": 1.5, "user_label": "scam"},
    {"predicted_verdict": "scam", "predicted_probability": 0.5, "user_label": "unsure"},
])
def test_feedback_validation(rules_only_client, bad):
    assert rules_only_client.post("/feedback", json=bad).status_code == 422


def test_metrics_endpoint_counts_predictions(rules_only_client):
    rules_only_client.post("/predict", json={"text": SCAM})
    body = rules_only_client.get("/metrics").text
    assert "scamshield_predictions_total" in body and "scamshield_predict_seconds_bucket" in body
    assert SCAM[:20] not in body  # metrics never contain message text


def test_model_from_another_sklearn_version_is_refused(tmp_path):
    import joblib

    from scamshield.predict import DEFAULT_MODEL_PATH, ScamShield

    if not DEFAULT_MODEL_PATH.exists():
        pytest.skip("run `make train` first")
    bundle = joblib.load(DEFAULT_MODEL_PATH)
    assert ScamShield(DEFAULT_MODEL_PATH).model_loaded  # same version: accepted
    bundle["sklearn_version"] = "0.0.1"
    stale = tmp_path / "stale.joblib"
    joblib.dump(bundle, stale)
    shield = ScamShield(stale)
    assert not shield.model_loaded  # falls back to rules-only instead of trusting it
    assert shield.predict("Enter your UPI PIN to receive cashback").verdict == "scam"


def test_corrupt_model_file_falls_back_to_rules_only(tmp_path):
    from scamshield.predict import ScamShield

    bad = tmp_path / "bad.joblib"
    bad.write_bytes(b"not a model")
    assert not ScamShield(bad).model_loaded

"""Inference: ML model + explainable rules -> one verdict.

Hybrid logic:
  * model available  -> probability comes from a dedicated binary scam-vs-legit classifier;
                        a second classifier (trained on scams only) names the scam type;
                        rules supply the human-readable reasons.
                        If a very strong rule fires (score >= RULE_OVERRIDE) the probability is
                        raised to at least RULE_FLOOR, because patterns like "enter UPI PIN to
                        receive money" are never legitimate.
  * no model loaded  -> rules-only mode (lower recall, but the API still works).
"""

from __future__ import annotations

import logging
import os
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import sklearn

from . import rules

logger = logging.getLogger("scamshield")

RULE_OVERRIDE = 0.85
RULE_FLOOR = 0.90
SCAM_THRESHOLD = 0.80
SUSPICIOUS_THRESHOLD = 0.50

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "baseline.joblib"


@dataclass
class Verdict:
    scam_probability: float
    verdict: str  # "scam" | "suspicious" | "likely_safe"
    scam_type: str | None
    text: str  # the normalised message; finding spans are offsets into this string
    reasons: list[str] = field(default_factory=list)
    findings: list[dict] = field(default_factory=list)  # {id, reason, weight, spans: [[start, end], ...]}
    mode: str = "hybrid"  # "hybrid" | "rules_only"
    model_version: str | None = None


def _verdict_from(p: float) -> str:
    if p >= SCAM_THRESHOLD:
        return "scam"
    if p >= SUSPICIOUS_THRESHOLD:
        return "suspicious"
    return "likely_safe"


class ScamShield:
    def __init__(self, model_path: str | Path | None = None, transformer_path: str | Path | None = None):
        self.binary = None  # P(scam) head
        self.type_clf = None  # scam-type head, trained on scam messages only
        self.model_version: str | None = None
        path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        bundle = self._load_bundle(path) if path.exists() else None
        if bundle:
            self.binary = bundle["binary"]
            self.type_clf = bundle["type"]
            self.model_version = bundle.get("version")
            transformer_path = transformer_path or os.getenv("SCAMSHIELD_TRANSFORMER")
            if transformer_path:
                from .transformer_head import TransformerBinary

                self.binary = TransformerBinary(transformer_path)
                self.model_version = f"transformer-{Path(transformer_path).name}+{self.model_version}"

    @staticmethod
    def _load_bundle(path: Path) -> dict | None:
        """Load a model bundle, or return None (rules-only mode) if it was built with another scikit-learn.

        Unpickling across scikit-learn versions can fail or, worse, silently give wrong answers, so we refuse
        and ask for a retrain instead.
        """
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                bundle = joblib.load(path)
        except Exception as exc:  # noqa: BLE001 - any unpickling failure means "do not use this file"
            logger.warning(
                "Could not load %s (%s). Running rules-only. Retrain: python -m scamshield.train_baseline", path, exc
            )
            return None
        built_with = bundle.get("sklearn_version")
        if built_with != sklearn.__version__:
            logger.warning(
                "%s was built with scikit-learn %s but %s is installed. Running rules-only. "
                "Retrain: python -m scamshield.train_baseline", path.name, built_with, sklearn.__version__,
            )
            return None
        return bundle

    @property
    def model_loaded(self) -> bool:
        return self.binary is not None

    def predict(self, text: str) -> Verdict:
        text = rules.normalise(text)
        hits = rules.evaluate(text)
        rule_p = rules.combined_score(hits)
        ordered = sorted(hits, key=lambda h: -h.weight)
        reasons = [h.reason for h in ordered]
        findings = [
            {"id": h.id, "reason": h.reason, "weight": h.weight, "spans": [list(sp) for sp in h.spans]}
            for h in ordered
        ]

        if not self.model_loaded:
            rules_verdict = _verdict_from(rule_p)
            return Verdict(
                scam_probability=round(rule_p, 4),
                verdict=rules_verdict,
                scam_type=rules.top_scam_type(hits) if rules_verdict != "likely_safe" else None,
                text=text,
                reasons=reasons,
                findings=findings,
                mode="rules_only",
            )

        scam_idx = list(self.binary.classes_).index(1)
        model_p = float(self.binary.predict_proba([text])[0][scam_idx])

        final_p = model_p
        if rule_p >= RULE_OVERRIDE:
            final_p = max(model_p, RULE_FLOOR)

        verdict = _verdict_from(final_p)
        scam_type = None
        if verdict != "likely_safe":  # only pay for the type classifier when it will be shown
            scam_type = rules.top_scam_type(hits) if rule_p >= RULE_OVERRIDE else None
            scam_type = scam_type or str(self.type_clf.predict([text])[0])
        return Verdict(
            scam_probability=round(float(final_p), 4),
            verdict=verdict,
            scam_type=scam_type,
            text=text,
            reasons=reasons,
            findings=findings,
            mode="hybrid",
            model_version=self.model_version,
        )

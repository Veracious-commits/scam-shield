"""Train and evaluate the baseline (TF-IDF + logistic regression), two heads: scam-vs-legit and scam type.

Evaluation sets, each answering a different question:
  * synthetic held-out concepts: does it cope with pretexts it did not train on? (synthetic, so optimistic)
  * public held-out (if data/public/sms_spam.tsv exists): real genuine chat messages, so a real false-positive rate
  * tests/handwritten.csv: 30 hand-written messages used during development (a DEV set, not a clean test)
The clean test set, tests/locked_test.csv, is NOT used here. Evaluate it with scripts/eval_locked.py, rarely.

Run:  python -m scamshield.train_baseline             (fails if the metric gate is not met)
      python -m scamshield.train_baseline --no-gate   (always succeeds, e.g. in Docker builds)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import FeatureUnion, Pipeline

from . import rules
from .data import DEFAULT_PUBLIC, PUBLIC_SOURCE, build_dataset, type_training_rows
from .predict import SCAM_THRESHOLD, SUSPICIOUS_THRESHOLD, ScamShield
from .synth import SCAM_LABELS

ROOT = Path(__file__).resolve().parent.parent
HANDWRITTEN = ROOT / "tests" / "handwritten.csv"

# Metric gate = REGRESSION gate, not a quality claim. Thresholds sit below the scores observed on the current
# version so CI catches accidental breakage. Tighten them as the model and, above all, the data improve.
GATE = {
    "synthetic_scam_recall_min": 0.85,
    "synthetic_legit_fpr_max": 0.20,
    "handwritten_scam_recall_min": 0.70,
    "handwritten_legit_fpr_max": 0.35,
    "public_legit_fpr_max": 0.05,  # only checked when the public data is present
}

_TOKEN = r"[^\s.,;:!?()\[\]\"'\u201c\u201d\u0964|]+"  # split on spaces/punctuation; keeps Indic words whole


def build_pipeline(features: str = "char+word", C: float = 4.0) -> Pipeline:
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, lowercase=True)
    if features == "char":
        vec = char
    elif features == "char+word":
        word = TfidfVectorizer(analyzer="word", token_pattern=_TOKEN, ngram_range=(1, 2), min_df=2,
                               sublinear_tf=True, lowercase=True)
        vec = FeatureUnion([("char", char), ("word", word)])
    else:
        raise ValueError(f"unknown features: {features}")
    return Pipeline([("tfidf", vec), ("clf", LogisticRegression(max_iter=3000, class_weight="balanced", C=C))])


def fit_models(train: pd.DataFrame, features: str = "char+word", C: float = 4.0,
               feedback: pd.DataFrame | None = None) -> tuple[Pipeline, Pipeline]:
    """Fit the binary head (all rows plus optional consented feedback) and the type head (synthetic scams)."""
    binary_rows = train[["text", "is_scam"]]
    if feedback is not None and len(feedback):
        binary_rows = pd.concat([binary_rows, feedback[["text", "is_scam"]]], ignore_index=True)
    binary = build_pipeline(features, C)
    binary.fit(binary_rows["text"].map(rules.normalise), binary_rows["is_scam"])

    scams = type_training_rows(train)
    type_clf = build_pipeline(features, C)
    type_clf.fit(scams["text"].map(rules.normalise), scams["label"])
    return binary, type_clf


def make_shield(binary: Pipeline, type_clf: Pipeline, version: str = "in-memory") -> ScamShield:
    shield = ScamShield(model_path="/nonexistent")  # start empty, then inject the trained heads
    shield.binary, shield.type_clf, shield.model_version = binary, type_clf, version
    return shield


def binary_metrics(y_true_scam: list[int], y_pred_scam: list[int]) -> dict:
    pairs = list(zip(y_true_scam, y_pred_scam, strict=True))
    tp = sum(1 for t, p in pairs if t == 1 and p == 1)
    fp = sum(1 for t, p in pairs if t == 0 and p == 1)
    fn = sum(1 for t, p in pairs if t == 1 and p == 0)
    tn = sum(1 for t, p in pairs if t == 0 and p == 0)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    return {"n": len(pairs), "scam_precision": round(precision, 4), "scam_recall": round(recall, 4),
            "scam_f1": round(f1, 4), "legit_false_positive_rate": round(fpr, 4)}


def evaluate_systems(df: pd.DataFrame, shield: ScamShield) -> dict:
    """Compare rules-only, model-only and hybrid (at both verdict thresholds) on a dataframe (text, is_scam)."""
    y = df["is_scam"].tolist()
    texts = df["text"].tolist()
    rules_only = [int(rules.combined_score(rules.evaluate(t)) >= SUSPICIOUS_THRESHOLD) for t in texts]
    scam_idx = list(shield.binary.classes_).index(1)
    model_proba = shield.binary.predict_proba([rules.normalise(t) for t in texts])[:, scam_idx]
    model_only = [int(p >= SUSPICIOUS_THRESHOLD) for p in model_proba]
    hybrid_p = [shield.predict(t).scam_probability for t in texts]
    return {
        "rules_only": binary_metrics(y, rules_only),
        "model_only": binary_metrics(y, model_only),
        "hybrid": binary_metrics(y, [int(p >= SUSPICIOUS_THRESHOLD) for p in hybrid_p]),  # "suspicious" or "scam"
        "hybrid_strict": binary_metrics(y, [int(p >= SCAM_THRESHOLD) for p in hybrid_p]),  # only the "scam" verdict
    }


def evaluate_all(test: pd.DataFrame, shield: ScamShield) -> dict:
    results = {}
    synthetic = test[test["source"] != PUBLIC_SOURCE]
    results["synthetic_heldout_concepts"] = evaluate_systems(synthetic, shield)
    public = test[test["source"] == PUBLIC_SOURCE]
    if len(public):
        results["public_heldout"] = evaluate_systems(public, shield)
        results["public_heldout_ham_only"] = evaluate_systems(public[public["is_scam"] == 0], shield)
    if HANDWRITTEN.exists():
        hw = pd.read_csv(HANDWRITTEN)
        hw["is_scam"] = (hw["label"] != "legit").astype(int)
        results["handwritten_dev"] = evaluate_systems(hw, shield)
    return results


def _flatten(d: dict, prefix: str = "") -> dict[str, float]:
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        elif isinstance(v, (int, float)):
            out[key] = float(v)
    return out


def log_to_mlflow(args: argparse.Namespace, results: dict, version: str) -> None:
    try:
        import mlflow
    except ImportError:
        print("mlflow is not installed; skipping tracking (pip install -r requirements-mlops.txt)")
        return
    mlflow.set_tracking_uri(f"sqlite:///{ROOT / 'mlflow.db'}")  # file store is deprecated in recent MLflow
    mlflow.set_experiment("scam-shield-baseline")
    with mlflow.start_run(run_name=version):
        mlflow.log_params({"n_per_template": args.n_per_template, "seed": args.seed, "features": args.features,
                           "C": args.C, "compositional": not args.no_compositional,
                           "public": bool(args.public_path), "feedback_csv": str(args.feedback_csv or "")})
        mlflow.log_metrics(_flatten(results))
        mlflow.log_artifact(str(ROOT / "metrics" / "baseline_metrics.json"))
    print(f"Logged run {version}. Browse with: mlflow ui --backend-store-uri sqlite:///{ROOT / 'mlflow.db'}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-per-template", type=int, default=30)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--features", choices=["char", "char+word"], default="char+word")
    ap.add_argument("--C", type=float, default=4.0)
    ap.add_argument("--no-compositional", action="store_true", help="templates only, as in v0.2")
    ap.add_argument("--public-data", type=Path, default=DEFAULT_PUBLIC,
                    help="UCI SMS Spam TSV (scripts/fetch_public_data.py)")
    ap.add_argument("--no-public", action="store_true", help="ignore the public dataset even if it is present")
    ap.add_argument("--holdout-only", action="store_true",
                    help="save the model trained on the train split only (default: refit on all data for deployment)")
    ap.add_argument("--no-gate", action="store_true", help="skip the metric gate")
    ap.add_argument("--feedback-csv", type=Path, help="consented user feedback (text,label) added to the binary head")
    ap.add_argument("--mlflow", action="store_true", help="log params, metrics and the model bundle to mlflow.db")
    args = ap.parse_args(argv)
    args.public_path = None if args.no_public or not Path(args.public_data).exists() else Path(args.public_data)
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    train, test = build_dataset(args.n_per_template, args.seed, compositional=not args.no_compositional,
                                public_path=args.public_path)
    print(f"train={len(train)} test={len(test)}  public data: {'yes' if args.public_path else 'no'}  "
          f"features={args.features}  (synthetic test split by concept)")

    feedback = None
    if args.feedback_csv:
        feedback = pd.read_csv(args.feedback_csv).dropna(subset=["text"])
        feedback["is_scam"] = (feedback["label"] == "scam").astype(int)
        print(f"added {len(feedback)} consented feedback rows to the binary head")

    binary, type_clf = fit_models(train, args.features, args.C, feedback)
    version = hashlib.sha1(("|".join(sorted(train["text"])) + args.features + str(args.C)).encode()).hexdigest()[:8]
    shield = make_shield(binary, type_clf, f"baseline-{version}")

    scam_test = test[(test["is_scam"] == 1) & (test["source"] != PUBLIC_SOURCE)]
    pred = type_clf.predict(scam_test["text"].map(rules.normalise))
    print("\n=== Scam-type report, synthetic held-out concepts (scam messages only) ===")
    print(classification_report(scam_test["label"], pred, labels=SCAM_LABELS, zero_division=0))

    results = evaluate_all(test, shield)
    print("=== Scam-vs-legit metrics by system ===")
    for dataset, systems in results.items():
        print(f"\n[{dataset}]")
        for name, m in systems.items():
            print(f"  {name:13s} {m}")

    # Deployment model: refit on every concept (train + test). The metrics above come from the held-out
    # model, which is the honest estimate; the deployed model has seen all pretexts, so no held-out
    # score exists for it other than the locked test set.
    deployed_binary, deployed_type = binary, type_clf
    if not args.holdout_only:
        everything = pd.concat([train, test], ignore_index=True)
        deployed_binary, deployed_type = fit_models(everything, args.features, args.C, feedback)
        version = hashlib.sha1((version + "all").encode()).hexdigest()[:8]
        print(f"\nRefit on all {len(everything)} rows for deployment (version baseline-{version})")
    (ROOT / "models").mkdir(exist_ok=True)
    joblib.dump({"binary": deployed_binary, "type": deployed_type, "version": f"baseline-{version}",
                 "sklearn_version": sklearn.__version__}, ROOT / "models" / "baseline.joblib")
    (ROOT / "metrics").mkdir(exist_ok=True)
    (ROOT / "metrics" / "baseline_metrics.json").write_text(json.dumps({
        "model_version": f"baseline-{version}",
        "thresholds": {"scam": SCAM_THRESHOLD, "suspicious": SUSPICIOUS_THRESHOLD},
        "config": {"features": args.features, "C": args.C, "compositional": not args.no_compositional,
                   "public_data": bool(args.public_path), "deployed_refit_on_all": not args.holdout_only},
        "note": "Mostly synthetic data. Hindi/Hinglish/Kannada text needs native-speaker review. "
                "Metrics are from the held-out model; the locked test set is evaluated separately with "
                "scripts/eval_locked.py.",
        "results": results}, indent=2))
    print(f"\nSaved models/baseline.joblib (baseline-{version}) and metrics/baseline_metrics.json")

    if args.mlflow:
        log_to_mlflow(args, results, f"baseline-{version}")
    if args.no_gate:
        return 0

    failures = []
    s = results["synthetic_heldout_concepts"]["hybrid"]
    if s["scam_recall"] < GATE["synthetic_scam_recall_min"]:
        failures.append(f"synthetic scam recall {s['scam_recall']} < {GATE['synthetic_scam_recall_min']}")
    if s["legit_false_positive_rate"] > GATE["synthetic_legit_fpr_max"]:
        failures.append(f"synthetic legit FPR {s['legit_false_positive_rate']} > {GATE['synthetic_legit_fpr_max']}")
    if "handwritten_dev" in results:
        w = results["handwritten_dev"]["hybrid"]
        if w["scam_recall"] < GATE["handwritten_scam_recall_min"]:
            failures.append(f"hand-written scam recall {w['scam_recall']} < {GATE['handwritten_scam_recall_min']}")
        if w["legit_false_positive_rate"] > GATE["handwritten_legit_fpr_max"]:
            failures.append(
                f"hand-written legit FPR {w['legit_false_positive_rate']} > {GATE['handwritten_legit_fpr_max']}")
    if "public_heldout_ham_only" in results:
        h = results["public_heldout_ham_only"]["hybrid"]
        if h["legit_false_positive_rate"] > GATE["public_legit_fpr_max"]:
            failures.append(f"public ham FPR {h['legit_false_positive_rate']} > {GATE['public_legit_fpr_max']}")
    if failures:
        print("\nMETRIC GATE FAILED:\n  " + "\n  ".join(failures))
        return 1
    print("Metric gate passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

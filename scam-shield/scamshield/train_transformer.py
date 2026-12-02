"""Week 2: fine-tune a multilingual transformer for the scam-vs-legit head.

STATUS: UNTESTED. This was written without GPU or Hugging Face Hub access, so it has never been
run. Expect to debug it on Colab/Kaggle. Install first:  pip install -r requirements-transformer.txt

Uses the exact same data and concept-held-out split as the baseline so the comparison is fair. Run
`python scripts/fetch_public_data.py` first to include the public real-chat messages:
    python -m scamshield.train_transformer --model google/muril-base-cased --epochs 3

Compare its output in metrics/transformer_metrics.json against metrics/baseline_metrics.json,
and report BOTH on the hand-written set. If the transformer does not beat the baseline there,
say so in your README; that is a legitimate and credible finding.

Next steps after it works: export to ONNX (optimum), quantise, and measure p95 latency.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import precision_recall_fscore_support
from torch.utils.data import Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
)

from . import rules
from .data import DEFAULT_PUBLIC, PUBLIC_SOURCE, build_dataset

ROOT = Path(__file__).resolve().parent.parent


class TextDataset(Dataset):
    def __init__(self, df: pd.DataFrame, tokenizer, max_len: int = 128):
        self.enc = tokenizer(
            df["text"].map(rules.normalise).tolist(), truncation=True, padding=True, max_length=max_len
        )
        self.labels = df["is_scam"].tolist()

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, i):
        item = {k: torch.tensor(v[i]) for k, v in self.enc.items()}
        item["labels"] = torch.tensor(self.labels[i])
        return item


def metrics_for(pred: np.ndarray, labels: np.ndarray) -> dict:
    p, r, f1, _ = precision_recall_fscore_support(labels, pred, average="binary", zero_division=0)
    legit = labels == 0
    fpr = float((pred[legit] == 1).mean()) if legit.any() else 0.0
    return {
        "n": int(len(labels)),
        "scam_precision": round(float(p), 4),
        "scam_recall": round(float(r), 4),
        "scam_f1": round(float(f1), 4),
        "legit_false_positive_rate": round(fpr, 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="google/muril-base-cased")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-public", action="store_true", help="ignore data/public/sms_spam.tsv even if present")
    args = ap.parse_args()

    public = None if args.no_public or not DEFAULT_PUBLIC.exists() else DEFAULT_PUBLIC
    # Same data and split as train_baseline.py, so the two models are compared fairly.
    train, test = build_dataset(seed=args.seed, compositional=True, public_path=public)
    print(f"train={len(train)} test={len(test)} public data: {'yes' if public else 'no'}")
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForSequenceClassification.from_pretrained(args.model, num_labels=2)

    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=str(ROOT / "models" / "transformer"),
            num_train_epochs=args.epochs,
            per_device_train_batch_size=args.batch_size,
            learning_rate=args.lr,
            weight_decay=0.01,
            seed=args.seed,
            save_strategy="no",
            report_to="none",
        ),
        train_dataset=TextDataset(train, tok),
    )
    trainer.train()

    results = {}
    eval_sets = {"synthetic_heldout_concepts": test[test["source"] != PUBLIC_SOURCE]}
    if (test["source"] == PUBLIC_SOURCE).any():
        eval_sets["public_heldout"] = test[test["source"] == PUBLIC_SOURCE]
    hw_path = ROOT / "tests" / "handwritten.csv"
    if hw_path.exists():
        hw = pd.read_csv(hw_path)
        hw["is_scam"] = (hw["label"] != "legit").astype(int)
        eval_sets["handwritten"] = hw

    for name, df in eval_sets.items():
        logits = trainer.predict(TextDataset(df, tok)).predictions
        pred = logits.argmax(axis=-1)
        results[name] = metrics_for(pred, df["is_scam"].to_numpy())
        print(name, results[name])

    (ROOT / "metrics").mkdir(exist_ok=True)
    (ROOT / "metrics" / "transformer_metrics.json").write_text(
        json.dumps({"base_model": args.model, "epochs": args.epochs, "results": results}, indent=2)
    )
    trainer.save_model(str(ROOT / "models" / "transformer"))
    tok.save_pretrained(str(ROOT / "models" / "transformer"))


if __name__ == "__main__":
    main()

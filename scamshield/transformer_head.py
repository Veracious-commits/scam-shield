"""Optional: serve a fine-tuned transformer as the scam-vs-legit head.

Train it with `python -m scamshield.train_transformer` (on Colab/Kaggle), copy the resulting
`models/transformer/` folder next to the app, install `requirements-transformer.txt`, then start the
server with:

    SCAMSHIELD_TRANSFORMER=models/transformer uvicorn scamshield.api:app

It replaces only the binary head. The scam-type classifier and the rules still come from the baseline
bundle, so keep models/baseline.joblib in place. Measure latency again before deploying: a transformer is
far slower on CPU than the TF-IDF baseline.
"""

from __future__ import annotations

from pathlib import Path


class TransformerBinary:
    """Drop-in for the sklearn binary pipeline: has `classes_` and `predict_proba`."""

    classes_ = [0, 1]  # 1 = scam, matching train_transformer.py

    def __init__(self, path: str | Path, max_len: int = 128):
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as exc:  # pragma: no cover - depends on the environment
            raise RuntimeError(
                "SCAMSHIELD_TRANSFORMER is set but torch/transformers are not installed. "
                "Run: pip install -r requirements-transformer.txt"
            ) from exc
        self._torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(str(path))
        self.model = AutoModelForSequenceClassification.from_pretrained(str(path)).eval()
        self.max_len = max_len

    def predict_proba(self, texts):
        with self._torch.no_grad():
            enc = self.tokenizer(
                list(texts), truncation=True, padding=True, max_length=self.max_len, return_tensors="pt"
            )
            return self._torch.softmax(self.model(**enc).logits, dim=-1).numpy()

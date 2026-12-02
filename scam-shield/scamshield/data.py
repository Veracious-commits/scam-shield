"""Assemble training and test data from every source, and split it sensibly.

Sources:
  * synth.py   hand-drafted templates (en, Hinglish, Hindi, Kannada)
  * synth2.py  compositional generator (en, Hinglish): many pretexts, pressure phrases and actions
  * public     optional UCI SMS Spam Collection (real but dated UK/Singapore English):
               `python scripts/fetch_public_data.py` downloads it. Not committed: see that script for the licence.

Synthetic data is split BY CONCEPT (a pretext and all its languages) so test messages use pretexts the model
never trained on. Public messages are split 80/20 by a hash of the text, which is stable across runs.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from .synth import generate, split_by_concept
from .synth2 import generate_compositional

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PUBLIC = ROOT / "data" / "public" / "sms_spam.tsv"
PUBLIC_SOURCE = "uci-sms-spam"


def load_public(path: Path) -> pd.DataFrame:
    """UCI SMS Spam Collection (label<TAB>text). ham -> legit, spam -> other_scam (binary head only)."""
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "\t" not in line:
                continue
            tag, text = line.rstrip("\n").split("\t", 1)
            text = text.strip()
            if tag not in {"ham", "spam"} or not text:
                continue
            is_scam = int(tag == "spam")
            rows.append({"text": text, "label": "other_scam" if is_scam else "legit", "is_scam": is_scam,
                         "lang": "en", "concept": f"public/{tag}", "source": PUBLIC_SOURCE})
    return pd.DataFrame(rows).drop_duplicates(subset="text").reset_index(drop=True)


def is_public_test(text: str) -> bool:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16) % 5 == 0  # 20%


def build_dataset(
    n_per_template: int = 30,
    seed: int = 42,
    compositional: bool = True,
    public_path: Path | None = None,
    n_per_concept: int = 60,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (train, test)."""
    synthetic = generate(n_per_template, seed)
    if compositional:
        synthetic = pd.concat([synthetic, generate_compositional(n_per_concept, seed)], ignore_index=True)
        synthetic = synthetic.drop_duplicates(subset="text").reset_index(drop=True)
    train, test = split_by_concept(synthetic, seed=seed)

    if public_path and Path(public_path).exists():
        pub = load_public(Path(public_path))
        mask = pub["text"].map(is_public_test)
        train = pd.concat([train, pub[~mask]], ignore_index=True)
        test = pd.concat([test, pub[mask]], ignore_index=True)
    return train, test


def type_training_rows(train: pd.DataFrame) -> pd.DataFrame:
    """Rows for the scam-TYPE classifier: synthetic scams only (public spam has no meaningful type)."""
    return train[(train["is_scam"] == 1) & (train["source"] != PUBLIC_SOURCE)]

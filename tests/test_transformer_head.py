"""Skipped unless torch and transformers are installed (pip install -r requirements-transformer.txt)."""

import string

import pytest

pytest.importorskip("torch")
pytest.importorskip("transformers")

from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast  # noqa: E402

from scamshield.predict import ScamShield  # noqa: E402
from scamshield.transformer_head import TransformerBinary  # noqa: E402


@pytest.fixture(scope="module")
def tiny_model(tmp_path_factory):
    """A random, tiny, character-level BERT. Tests the plumbing, not the quality."""
    d = tmp_path_factory.mktemp("tiny")
    chars = list(string.ascii_letters + string.digits + string.punctuation)
    vocab = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"] + chars + ["##" + c for c in chars]
    (d / "vocab.txt").write_text("\n".join(vocab), encoding="utf-8")
    BertTokenizerFast(vocab_file=str(d / "vocab.txt"), do_lower_case=False, strip_accents=False).save_pretrained(d)
    cfg = BertConfig(vocab_size=len(vocab), hidden_size=32, num_hidden_layers=1, num_attention_heads=2,
                     intermediate_size=64, max_position_embeddings=512)
    BertForSequenceClassification(cfg).save_pretrained(d)
    return d


def test_probabilities_are_valid(tiny_model):
    head = TransformerBinary(tiny_model)
    proba = head.predict_proba(["Update your KYC now", "see you at lunch", "x" * 3000])
    assert proba.shape == (3, 2)
    assert all(abs(row.sum() - 1.0) < 1e-5 for row in proba)


def test_scamshield_can_use_it_as_the_binary_head(tiny_model):
    shield = ScamShield(transformer_path=tiny_model)  # needs models/baseline.joblib for the type head
    if not shield.model_loaded:
        pytest.skip("run `make train` first")
    assert shield.model_version.startswith("transformer-")
    v = shield.predict("Enter your UPI PIN to receive cashback")
    assert v.mode == "hybrid"
    assert v.verdict == "scam"  # the PIN rule's safety floor applies whatever the transformer says
    assert 0.0 <= v.scam_probability <= 1.0

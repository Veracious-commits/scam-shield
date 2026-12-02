from scamshield.data import build_dataset
from scamshield.synth import LABELS, TEMPLATES, generate, split_by_concept
from scamshield.synth2 import generate_compositional


def test_every_template_slot_is_filled():
    df = generate(n_per_template=5, seed=1)
    assert not df["text"].str.contains(r"[{}]", regex=True).any()


def test_generation_is_deterministic():
    assert generate(5, seed=7).equals(generate(5, seed=7))


def test_split_has_no_concept_leakage():
    train, test = split_by_concept(generate(10, seed=1))
    assert set(train["concept"]).isdisjoint(set(test["concept"]))


def test_every_label_appears_in_both_splits():
    train, test = build_dataset(n_per_template=10, n_per_concept=10, compositional=True, public_path=None)
    assert set(train["label"]) == set(LABELS) == set(test["label"])


def test_compositional_data_is_varied_and_fully_filled():
    df = generate_compositional(n_per_concept=40, seed=3)
    assert not df["text"].str.contains(r"[{}]", regex=True).any()
    assert df["text"].nunique() == len(df)  # no duplicates
    scam = df[df["is_scam"] == 1]
    # many distinct surface forms per scam type, not a handful of templates
    assert scam.groupby("label")["text"].nunique().min() >= 100
    assert set(df["lang"]) == {"en", "hi_en"}


def test_deliberately_uncovered_scam_kinds_stay_out_of_the_generator():
    # These are the "novel" kinds in tests/locked_test.csv. If you add them, re-label that set.
    text = " ".join(generate_compositional(n_per_concept=40, seed=3)["text"]).lower()
    for phrase in ("police custody", "gift parcel", "free fire", "wrong number", "lpg subsidy"):
        assert phrase not in text


def test_all_four_languages_are_represented():
    langs = {lang for concepts in TEMPLATES.values() for c in concepts.values() for lang in c}
    assert langs == {"en", "hi_en", "hi", "kn"}

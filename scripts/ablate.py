"""Measure what each improvement contributes, on data the model was not trained on.

    python scripts/fetch_public_data.py && python scripts/ablate.py

Compares variants on the held-out parts of: synthetic concepts (optimistic), public real chat (false-positive
rate on genuine messages) and the 30-message dev set. It never touches tests/locked_test.csv.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scamshield import train_baseline as tb  # noqa: E402
from scamshield.data import DEFAULT_PUBLIC, build_dataset, is_public_test, load_public  # noqa: E402

VARIANTS = [
    ("v0.2 templates, char", dict(compositional=False, public=False, features="char")),
    ("+ compositional data", dict(compositional=True, public=False, features="char")),
    ("+ word features", dict(compositional=True, public=False, features="char+word")),
    ("+ public real chat", dict(compositional=True, public=True, features="char+word")),
]


def main() -> None:
    have_public = DEFAULT_PUBLIC.exists()
    held = None
    if have_public:
        pub = load_public(DEFAULT_PUBLIC)
        held = pub[pub["text"].map(is_public_test)]  # same held-out public messages for every variant
    rows = []
    for name, cfg in VARIANTS:
        if cfg["public"] and not have_public:
            continue
        train, test = build_dataset(compositional=cfg["compositional"],
                                    public_path=DEFAULT_PUBLIC if cfg["public"] else None)
        if held is not None and not cfg["public"]:
            train = train[~train["text"].isin(held["text"])]
        binary, type_clf = tb.fit_models(train, cfg["features"])
        shield = tb.make_shield(binary, type_clf)
        r = tb.evaluate_all(test, shield)
        row = {"variant": name, "n_train": len(train)}
        for key, label in [("synthetic_heldout_concepts", "synth"), ("handwritten_dev", "dev")]:
            m = r[key]["hybrid"]
            row[f"{label}_recall"], row[f"{label}_fpr"] = m["scam_recall"], m["legit_false_positive_rate"]
        if held is not None:
            m = tb.evaluate_systems(held, shield)["hybrid"]
            row["pubchat_recall"], row["pubchat_fpr"] = m["scam_recall"], m["legit_false_positive_rate"]
        rows.append(row)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()

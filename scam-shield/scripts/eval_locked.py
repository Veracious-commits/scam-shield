"""Evaluate the saved model on the locked test set (tests/locked_test.csv, 80 hand-written messages).

    python scripts/eval_locked.py                         # the locked set
    python scripts/eval_locked.py data/real/mine.csv      # your own CSV with columns text,label ("legit" or a scam type)
    python scripts/eval_locked.py --errors                # also list the mistakes

Use this RARELY. Every time you look at these results and then change the model to fix a mistake, the set
stops being a clean test. Tune on tests/handwritten.csv and the held-out splits instead, and only come
here to report. The `novel` column marks 5 scam kinds that the data generator and rules deliberately
do not cover, so those rows estimate performance on scam kinds the system has never been shown.

Caveat: an AI assistant wrote this set, the templates and the rules, so it shares their blind spots.
Real labelled messages from real people will always be a better test.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scamshield.predict import ScamShield  # noqa: E402
from scamshield.train_baseline import binary_metrics  # noqa: E402

DEFAULT = Path(__file__).resolve().parent.parent / "tests" / "locked_test.csv"


def main() -> None:
    shield = ScamShield()
    if not shield.model_loaded:
        raise SystemExit("No usable model. Run: python -m scamshield.train_baseline")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    df = pd.read_csv(args[0] if args else DEFAULT)
    if "novel" not in df.columns:
        df["novel"] = 0
    if "lang" not in df.columns:
        df["lang"] = "?"
    df["is_scam"] = (df["label"] != "legit").astype(int)
    df["p"] = [shield.predict(t).scam_probability for t in df["text"]]
    print(f"model {shield.model_version}  n={len(df)} "
          f"({df['is_scam'].sum()} scam, {(1 - df['is_scam']).sum()} genuine)\n")
    for th in (0.5, 0.8):
        flagged = (df["p"] >= th).astype(int)
        m = binary_metrics(df["is_scam"].tolist(), flagged.tolist())
        print(f"threshold {th}: precision {m['scam_precision']:.2f}  recall {m['scam_recall']:.2f}  "
              f"F1 {m['scam_f1']:.2f}  genuine-flagged {m['legit_false_positive_rate']:.2f}")
    scams = df[df["is_scam"] == 1]
    print("\nrecall on scams by kind (threshold 0.5):")
    for novel, name in [(0, "kinds the generator/rules cover"), (1, "novel kinds (never shown)")]:
        part = scams[scams["novel"] == novel]
        if len(part):
            print(f"  {name:34s} {(part['p'] >= 0.5).mean():.2f}  ({(part['p'] >= 0.5).sum()}/{len(part)})")
    print("\nrecall on scams by language (threshold 0.5):")
    for lang, part in scams.groupby("lang"):
        print(f"  {lang:6s} {(part['p'] >= 0.5).mean():.2f}  ({(part['p'] >= 0.5).sum()}/{len(part)})")
    if "--errors" in sys.argv:
        print("\nerrors at 0.5:")
        for _, r in df[(df["p"] >= 0.5) != (df["is_scam"] == 1)].iterrows():
            print(f"  {'MISSED SCAM' if r['is_scam'] else 'FALSE ALARM'} p={r['p']:.2f} [{r['lang']}] {r['text'][:100]}")


if __name__ == "__main__":
    main()

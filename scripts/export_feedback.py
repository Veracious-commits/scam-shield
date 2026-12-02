"""Export consented feedback to CSV, then retrain with it:

    python scripts/export_feedback.py data/feedback_export.csv
    python -m scamshield.train_baseline --feedback-csv data/feedback_export.csv --mlflow

Only rows where the user ticked the consent box have message text; everything else is skipped.
Review the export by hand before training. Feedback is user-supplied and can be wrong or hostile.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scamshield import feedback  # noqa: E402

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/feedback_export.csv")
    print(f"Exported {feedback.export_consented(out)} consented rows to {out}")

"""Opt-in feedback store (SQLite).

Message text is saved ONLY when the user explicitly consents for that submission. Without consent we
keep just the verdict the model gave and the label the user says is correct, which is enough to track
how often the model is wrong but cannot be used to retrain.
"""

from __future__ import annotations

import csv
import os
import sqlite3
import time
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "feedback.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    predicted_verdict TEXT NOT NULL,
    predicted_probability REAL NOT NULL,
    user_label TEXT NOT NULL CHECK (user_label IN ('scam', 'legit')),
    text TEXT
)
"""


def db_path() -> Path:
    return Path(os.getenv("SCAMSHIELD_FEEDBACK_DB", str(DEFAULT_DB)))


def _connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(_SCHEMA)
    return conn


def save(predicted_verdict: str, predicted_probability: float, user_label: str,
         text: str | None, consent: bool, path: Path | None = None) -> bool:
    """Store one feedback row. Returns True if the message text was stored."""
    keep_text = bool(consent and text and text.strip())
    with _connect(path) as conn:
        conn.execute(
            "INSERT INTO feedback (ts, predicted_verdict, predicted_probability, user_label, text) VALUES (?,?,?,?,?)",
            (time.time(), predicted_verdict, predicted_probability, user_label, text if keep_text else None),
        )
    return keep_text


def export_consented(out_csv: Path, path: Path | None = None) -> int:
    """Write consented rows (text, label) to CSV for retraining. Returns the row count."""
    with _connect(path) as conn:
        rows = conn.execute(
            "SELECT text, user_label FROM feedback WHERE text IS NOT NULL ORDER BY id"
        ).fetchall()
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["text", "label"])
        w.writerows(rows)
    return len(rows)

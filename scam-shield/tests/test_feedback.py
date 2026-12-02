import csv
import sqlite3

from scamshield import feedback


def rows(path):
    return sqlite3.connect(path).execute("SELECT predicted_verdict, user_label, text FROM feedback").fetchall()


def test_text_is_dropped_without_consent(tmp_path):
    db = tmp_path / "fb.db"
    assert feedback.save("scam", 0.9, "legit", "secret message", consent=False, path=db) is False
    assert rows(db) == [("scam", "legit", None)]


def test_text_is_kept_with_consent(tmp_path):
    db = tmp_path / "fb.db"
    assert feedback.save("likely_safe", 0.1, "scam", "send me your otp", consent=True, path=db) is True
    assert rows(db) == [("likely_safe", "scam", "send me your otp")]


def test_consent_with_blank_text_stores_nothing(tmp_path):
    db = tmp_path / "fb.db"
    assert feedback.save("scam", 0.9, "scam", "   ", consent=True, path=db) is False


def test_export_contains_only_consented_rows(tmp_path):
    db = tmp_path / "fb.db"
    feedback.save("scam", 0.9, "legit", "no consent here", consent=False, path=db)
    feedback.save("scam", 0.9, "scam", "consented text", consent=True, path=db)
    out = tmp_path / "out.csv"
    assert feedback.export_consented(out, path=db) == 1
    data = list(csv.DictReader(open(out, encoding="utf-8")))
    assert data == [{"text": "consented text", "label": "scam"}]

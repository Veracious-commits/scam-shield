"""Locust alternative:  locust -f scripts/locustfile.py --host http://localhost:8000"""

import csv
import random
from pathlib import Path

from locust import HttpUser, between, task

_CSV = Path(__file__).parent.parent / "tests" / "handwritten.csv"
with open(_CSV, encoding="utf-8") as _f:
    SAMPLES = [r["text"] for r in csv.DictReader(_f)]


class Checker(HttpUser):
    wait_time = between(0.5, 2)

    @task
    def predict(self):
        self.client.post("/predict", json={"text": random.choice(SAMPLES)})

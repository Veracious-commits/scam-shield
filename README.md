# Scam Shield

Paste a suspicious SMS, WhatsApp message or UPI request. Scam Shield **marks the phrases that look like a
scam, explains each one in plain language, and gives a likelihood**. It understands English, Hinglish, Hindi
and Kannada. It ships as a web app, a JSON API, and a Chrome extension.

![Desktop result](docs/screenshots/desktop-scam.png)

<p>
  <img src="docs/screenshots/mobile-scam.png" width="260" alt="Mobile result">
</p>

**Why:** online fraud is an everyday risk in India. McAfee's 2026 "State of the Scamiverse" survey found roughly
half of Indian respondents had lost money to scams, and most scams finished within 30 minutes, so a check has
to be fast and has to explain itself rather than just return a score.

> **Status: v0.3, a complete working system trained mostly on synthetic data.** The software around the model
> (API, UI, extension, monitoring, tests) is solid. The model is a baseline: it is only as good as the scam kinds
> it has been shown, and it has never been tested on a large set of real Indian messages. Read "Results" and
> "Limitations" before quoting any number.

## Quickstart

**Fastest:** needs only Python 3.10+.

```bash
python start.py
```

It installs missing packages, trains the model if there isn't a usable one (a few seconds), picks a free port,
starts the server and opens your browser. Add `--no-browser` or `--port 8001` if you want.

**Better accuracy:** also download the public real-chat dataset once, then retrain (see "Data" for what it is):

```bash
python scripts/fetch_public_data.py
python -m scamshield.train_baseline
```

**Development setup** (tests, lint):

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
make train        # generate data, train, evaluate -> models/ and metrics/
make test         # 51 Python tests
make serve        # web UI at http://localhost:8000, API docs at /docs
```

**Docker with monitoring** (Prometheus + Grafana): `docker compose up --build`, then open
`localhost:8000` (app), `localhost:9090` (Prometheus), `localhost:3000` (Grafana, admin/admin; change it).

**Chrome extension:** open `chrome://extensions`, enable Developer mode, choose **Load unpacked**, and select
the `extension/` folder. Select text on any page, right-click, **Check selection with Scam Shield**. The
extension talks to `http://localhost:8000` by default; change it under the extension's options.

```bash
curl -s -X POST localhost:8000/predict -H 'content-type: application/json' \
  -d '{"text":"Cashback of Rs 499 is waiting. Enter your UPI PIN to receive it."}'
```

## How it works

```
text -> normalise -+-> binary classifier (char + word TF-IDF, logistic regression) -> P(scam) -+
                   +-> type classifier (scam messages only) ------------------------------- +-> verdict
                   +-> rule layer (multilingual regex) -> reasons + highlight spans ---------+
```

* **Rules** produce the marked phrases and reasons, and act as a safety floor for patterns that are never
  legitimate, such as a UPI PIN "to receive" money. A strong rule lifts the probability to at least 0.90.
* The rules understand context: "123456 is your OTP... do not share it" is the bank protecting you, not a
  request for your OTP, and is not flagged.
* Verdicts: `scam` (p >= 0.8), `suspicious` (0.5 to 0.8), `likely_safe` (< 0.5).
* Without a model file the API falls back to **rules-only mode** instead of failing.

## API

| Endpoint | Purpose |
|---|---|
| `POST /predict` | `{"text": "..."}` returns `scam_probability`, `verdict`, `scam_type`, normalised `text`, `reasons`, and `findings` (rule id, reason, and `spans` as character offsets into `text`) |
| `POST /feedback` | the user's correction; stores message text only if `consent_to_store_text` is true |
| `GET /health` | status and model version |
| `GET /metrics` | Prometheus metrics: predictions by verdict, latency, probability histogram, feedback, 429s |

## Privacy and security

* `/predict` never stores or logs message text, and a test enforces it. Metrics never contain text.
* Feedback keeps the text **only** when the user ticks a consent box for that submission. Without it, only the
  verdict and the user's label are kept.
* The UI makes no third-party requests: fonts are self-hosted, and a strict Content-Security-Policy
  (`default-src 'none'`, scripts and styles from self only) is set, along with `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on API responses.
* User text is rendered with `textContent` only. The browser smoke test pastes `<img onerror=...>` and
  confirms it is shown as text and never runs.
* Rate limiting: 60 requests/min per client on `/predict` and `/feedback` (`RATE_LIMIT_PER_MIN`, 0 disables).
  It is in-memory, so it is per process; for several workers use a shared limiter at your proxy.
* Run one uvicorn worker per container. Several workers in one container would split the in-memory limiter
  and the Prometheus counters; scale by adding containers instead.

## Data

| Source | What it is | Used for |
|---|---|---|
| Templates (`synth.py`) | 3-4 hand-drafted phrasings per scam idea in English, Hinglish, Hindi, Kannada | training |
| Compositional generator (`synth2.py`) | scams built from pretext + pressure + action, so one type appears with many wordings; plus many families of genuine messages that reuse scam vocabulary (OTP, KYC, bank, parcel, links) | training, English and Hinglish only |
| UCI SMS Spam Collection (optional, `scripts/fetch_public_data.py`) | ~5,500 real English texts from the UK and Singapore, 2000s. CC BY 4.0: credit Almeida, Gomez Hidalgo and Yamakami (2011) | training and a real false-positive check. **Not Indian data**, no UPI or KYC scams in it |
| `tests/handwritten.csv` | 30 hand-written messages used while developing | **dev set** (not clean) |
| `tests/locked_test.csv` | 80 hand-written messages (40 scam, 40 genuine) written before the improvements and not tuned against | test set, see below |

Synthetic data is split **by concept** (a pretext in all its languages), so held-out test messages use pretexts
the model never trained on. The saved model is refit on all data after evaluation; the metrics come from the
held-out model.

**Five scam kinds are deliberately left out of the generator and rules** (relative-in-custody, romance/gift-parcel,
game giveaways, wrong-number crypto chats, LPG-subsidy phishing). They are tagged `novel` in the locked set so
we can see how the system does on scam kinds it has never been shown. A test stops anyone adding them by accident.

**Who wrote what:** an AI assistant drafted the templates, the generator, the rules, the dev set and the locked
set. They share the same blind spots, and the Hindi, Hinglish and Kannada text has not been reviewed by
native speakers.

## Results (baseline-5ab0d40a)

### Locked test set (n=80), evaluated twice: before and after the accuracy work

| Version | Threshold | Precision | Recall | F1 | Genuine flagged |
|---|---|---|---|---|---|
| Before: v0.2 (templates only) | 0.5 | 0.80 | 0.82 | 0.81 | **0.20** |
| Before: v0.2 (templates only) | 0.8 | 0.96 | 0.60 | 0.74 | 0.03 |
| After: v0.3 | 0.5 | 0.95 | 0.97 | 0.96 | **0.05** |
| After: v0.3 | 0.8 | 1.00 | 0.90 | 0.95 | 0.00 |

After: recall is 35/35 on scam kinds the generator and rules cover, but only **4/5 on the novel kinds**, and the
five mistakes at 0.5 are one missed wrong-number crypto chat and two Hindi/Kannada genuine messages. The main gain
is fewer false alarms (20% down to 5%) plus better recall on scams.

**Why you should not take these numbers at face value:**

* The "35/35" is the generator and rules being built around the same catalogue of scam kinds that the locked set
  was written from. It shows coverage of known kinds, **not** generalisation to new ones. The novel row (4 of 5)
  is the only honest generalisation signal, and 5 messages cannot support a conclusion.
* The same author wrote the data and the test, and each message moves recall by 2.5 points at n=40.
* The set was used to compare "before" and "after" exactly once each. Two rule fixes were informed by common OTP
  message formats that also appear in it; this is disclosed here rather than hidden.
* A real test needs messages collected from real people. `scripts/eval_locked.py your_file.csv` scores any CSV.

**Correction:** an earlier build of this README reported a "before" score of 50% recall and 3% false alarms. That
number could not be reproduced after the project was rebuilt; retraining the old recipe repeatedly gives the
figures in the table above (deterministically), so those are the ones to trust.

### Held-out evaluation (model trained on the train split only)

| Eval set | Threshold | Precision | Recall | F1 | Genuine flagged |
|---|---|---|---|---|---|
| Synthetic, unseen pretexts (n=2071) | 0.5 | 0.90 | 1.00 | 0.95 | 0.145 |
| Synthetic, unseen pretexts (n=2071) | 0.8 | 0.95 | 0.95 | 0.95 | 0.069 |
| Public real chat, held out (n=1056) | 0.5 | 0.98 | 0.94 | 0.96 | 0.002 |
| Hand-written dev set (n=30) | 0.5 | 0.94 | 0.89 | 0.91 | 0.083 |
| Hand-written dev set (n=30) | 0.8 | 0.94 | 0.83 | 0.88 | 0.083 |

The public-chat row is in-distribution (held-out from the same dataset the model trained on), so it shows the
model stays calm about ordinary chat, not that it handles unfamiliar real-world messages. Rules alone catch 60%
of synthetic scams and 39% of dev-set scams with no false alarms; the model supplies the rest.

### What each improvement contributed (`python scripts/ablate.py`)

| Variant | Synthetic genuine flagged | Dev genuine flagged | Real chat genuine flagged |
|---|---|---|---|
| v0.2: templates, char features | 0.389 | 0.250 | 0.098 |
| + compositional data (with new genuine families) | 0.190 | 0.083 | 0.219 |
| + word features | 0.171 | 0.083 | 0.216 |
| + public real chat | 0.145 | 0.083 | 0.002 |

More scam variety alone first made the model **suspicious of ordinary chat**, until real genuine messages were
added. The takeaway is that false alarms come from too little variety in *genuine* messages, not just scams.

### Known weak spots

* **Hindi and Kannada:** both locked-set false alarms were genuine Hindi/Kannada messages; there is far less
  non-English genuine training data.
* **Scam type:** the type classifier is weak on pretexts it has not seen (about 36% recall on `other_scam`
  held-out), so the UI labels the type "a best guess".
* **Threshold trade-off:** at 0.5 you catch more scams but flag more genuine messages. That is why the UI says
  "Suspicious" for the middle band instead of "scam".
* The CI metric gate is a regression guard, not a quality bar.

## Performance

In-process: p50 1.9 ms, p95 4.5 ms per prediction. Over HTTP (`scripts/loadtest.py`, one uvicorn worker on a
**1-CPU machine shared with the load generator**, so the high-concurrency rows are pessimistic):

| Concurrent clients | Throughput | p50 | p95 |
|---|---|---|---|
| 1 | 178 req/s | 5.7 ms | 7.9 ms |
| 5 | 180 req/s | 26.7 ms | 43.9 ms |
| 20 | 147 req/s | 77.2 ms | 396.3 ms |

The service is CPU-bound. Scale with more containers.

## What was verified, and what was not

| Verified by running it | How |
|---|---|
| Python code | 51 tests pass and 1 test module is skipped unless torch is installed (it passed in an earlier environment, not re-run after the rebuild), plus lint |
| Training, evaluation, refit-on-all, MLflow logging | run end to end; model training is deterministic |
| Rebuild fidelity | the project was rebuilt after an environment reset; the ablation table, held-out metrics, model hash and locked-set results reproduced exactly |
| Web UI | headless Chromium on desktop and mobile: renders, marks phrases, no console errors, HTML-injection check |
| Extension **logic** | 15 tests run the extension's real source against a live server with a mock of Chrome's APIs |
| Transformer training script | ran end to end on transformers 5.x with a tiny offline model; the optional serving switch is tested the same way |
| Model safety | a model built with another scikit-learn version is refused (rules-only fallback) instead of trusted |
| Clean install | fresh virtualenv, `python start.py` installs, trains and serves |

| Not verified | Why |
|---|---|
| **The extension inside real Chrome** | | Chrome extension | loaded unpacked in real Chrome and used for right-click and popup checks |
| **`docker build` and `docker compose up`**, Grafana dashboard | no Docker where this was built |
| **A real transformer fine-tune** | no GPU or Hugging Face access. Use `notebooks/finetune_colab.ipynb` |
| **GitHub CI** | the workflow's commands were run locally, but the workflow itself has never run |
| **Real-world accuracy** | no large set of real labelled Indian messages exists yet |
| **Assistive technology** | keyboard and screen-reader support was designed for, not tested |

Run the browser and extension tests yourself, with the server running:

```bash
npm install --no-save puppeteer && node scripts/ui_smoke.mjs
cd tests/extension && npm install && npm test
```

## Improving accuracy from here

1. **Collect real messages** (the single biggest win). Save a CSV with columns `text,label` (`legit` or a scam type)
   under `data/real/` (git-ignored: real messages contain personal data, never commit them). Score with
   `python scripts/eval_locked.py data/real/mine.csv`. Aim for 200+ messages from several people, 25% or more genuine.
2. **Fine-tune a transformer** on a GPU: open `notebooks/finetune_colab.ipynb` in Google Colab. Keep it only if it
   beats the baseline on your real messages, not just the synthetic ones.
3. **Retrain from consented feedback** collected by the app:

```bash
python scripts/export_feedback.py data/feedback_export.csv     # consented rows only
# review the CSV by hand: feedback is user-supplied and can be wrong or hostile
python -m scamshield.train_baseline --feedback-csv data/feedback_export.csv --mlflow
```

`--mlflow` needs `pip install -r requirements-mlops.txt` and logs to `mlflow.db`; browse with
`mlflow ui --backend-store-uri sqlite:///mlflow.db`.

## Using a fine-tuned transformer (optional)

1. Fine-tune with the Colab notebook (or `python -m scamshield.train_transformer --model google/muril-base-cased`).
2. Compare `metrics/transformer_metrics.json` with `metrics/baseline_metrics.json`.
3. Copy `models/transformer/` to the server, install `requirements-transformer.txt`, and start with
   `SCAMSHIELD_TRANSFORMER=models/transformer python start.py`.

The transformer replaces only the scam-vs-legit head, and is much slower on CPU, so measure latency first.

## Limitations

* Mostly synthetic training data; real scams are more varied and change quickly.
* It only sees text. A real bank OTP message looks legitimate even when a scammer on the phone is pressuring
  the victim to read it out.
* Four language variants only; no code-mixed Kannada-English or regional dialects.
* Rules are regex-based and can be evaded with spelling tricks.
* The UI is English-only (input can be in any supported language).
* The rate limiter and metrics assume a single process per container.
* `models/baseline.joblib` is tied to the scikit-learn version it was built with. If yours differs, the server
  refuses the file and runs rules-only until you retrain (`python start.py` does this automatically).

## Roadmap

- [x] Synthetic data, rules with highlight spans, FastAPI service, rate limiting, metrics, web UI, extension
- [x] Docker, compose with Prometheus and Grafana, CI, MLflow tracking, consented feedback and retraining
- [x] Compositional data, real genuine chat, word features, more scam kinds in the rules, locked test set
- [x] Transformer training and serving code, tested on a tiny offline model; Colab notebook
- [ ] Collect a larger real, consented, de-identified labelled set and report on it
- [ ] Run the Colab fine-tune and compare it against the baseline
- [ ] Native-speaker review of the Hindi, Hinglish and Kannada text; more non-English genuine messages
- [ ] Load the extension in real Chrome and fix whatever breaks
- [ ] Deploy a public demo with HTTPS, and record a demo video

## Publishing to GitHub

See [`docs/PUSH_TO_GITHUB.md`](docs/PUSH_TO_GITHUB.md).

## Layout

```
start.py       one-command launcher
scamshield/    api.py predict.py rules.py data.py synth.py synth2.py feedback.py ratelimit.py
               train_baseline.py train_transformer.py transformer_head.py
               static/ (the web UI: index.html app.css app.js fonts/)
extension/     Chrome extension (Manifest V3)
monitoring/    Prometheus config and Grafana dashboard
notebooks/     finetune_colab.ipynb
scripts/       fetch_public_data.py ablate.py eval_locked.py loadtest.py locustfile.py export_feedback.py ui_smoke.mjs
tests/         Python tests, handwritten.csv (dev), locked_test.csv (test), extension/ (Node tests)
docs/          screenshots, PUSH_TO_GITHUB.md
```

Fonts (Atkinson Hyperlegible, Bricolage Grotesque, Noto Sans Devanagari and Kannada) are SIL OFL 1.1; see
`scamshield/static/fonts/LICENSES.txt`. The optional public dataset is CC BY 4.0 (see above). Code is MIT.

# Publishing Scam Shield to GitHub

You do this part yourself, because it needs your GitHub login. Never paste a token or password into a chat.

## 1. Before the first commit

- [ ] Open `LICENSE` and check the name on line 3 is how you want to be credited.
- [ ] Decide whether the repo is public. It is safe to make public: the model, datasets, databases and your
      feedback data are git-ignored (see `.gitignore`), and the dry run staged no secrets.
- [ ] Never commit real messages. Keep them in `data/real/` (git-ignored).
- [ ] If you will deploy anywhere, change the default Grafana password in `docker-compose.yml` first.

## 2. Create the repository and push

Create an **empty** repository on github.com (no README, no .gitignore, no licence; this project has them),
then in the project folder:

```bash
git init -b main
git add .
git status                     # sanity check: no .joblib, .db, .tsv or data/ files should be listed
git commit -m "Scam Shield v0.3: scam checker with web UI, API and Chrome extension"
git remote add origin https://github.com/YOUR_USERNAME/scam-shield.git
git push -u origin main
```

GitHub will ask you to sign in. Use the browser prompt or a personal access token via the Git credential manager,
or the GitHub CLI: `gh auth login`, then `gh repo create scam-shield --public --source=. --push`.

## 3. Watch the first CI run

Open the **Actions** tab. The workflow in `.github/workflows/ci.yml` has never run on GitHub, so expect to fix
something. Two jobs:

- `python`: lint, download the public dataset, train with the metric gate, run the tests.
- `ui-and-extension`: starts the server, runs the browser smoke test and the extension tests.

If a job fails, open it, copy the red error, and send it to me.

## 4. Making changes afterwards

```bash
git checkout -b improve-hindi-data
# ...edit...
pytest -q && ruff check .
git add -A && git commit -m "Describe the change"
git push -u origin improve-hindi-data       # then open a pull request on GitHub
```

Changes that affect accuracy: run `python scripts/ablate.py` and compare. Keep `tests/locked_test.csv` for
reporting only. If you fix a mistake it shows, you have turned it into training data and it is no longer a clean test.

## 5. Make the repo look good

- Add a short description and topics (for example `scam-detection`, `fastapi`, `nlp`, `india`).
- Pin the repo on your profile. The README already has screenshots and honest results.
- Once the Chrome extension works in real Chrome, add a short demo GIF to the README.
- Put a one-line, honest summary on your resume, for example: "Built a multilingual scam-message checker
  (FastAPI, scikit-learn, Chrome extension) with explainable highlights, privacy-first design and an
  evaluation methodology that separates dev and locked test sets." Do not quote accuracy numbers until you have
  tested on real messages.

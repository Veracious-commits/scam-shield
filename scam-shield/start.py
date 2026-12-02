"""One-command launcher:  python start.py

Installs missing packages, trains the model if there isn't one, picks a free port, starts the server
and opens your browser. When it has to train, it first downloads the public SMS Spam Collection (CC BY 4.0,
about 0.5 MB, from GitHub) because that makes the model much calmer about ordinary chat messages. Skip that
with --no-download. Options:  --port 8000  --no-browser  --host 127.0.0.1  --no-download
"""

from __future__ import annotations

import argparse
import importlib.util
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "baseline.joblib"


def ensure_dependencies() -> None:
    needed = {"sklearn": "scikit-learn", "pandas": "pandas", "fastapi": "fastapi", "uvicorn": "uvicorn",
              "joblib": "joblib", "prometheus_client": "prometheus-client", "pydantic": "pydantic"}
    missing = [pkg for mod, pkg in needed.items() if importlib.util.find_spec(mod) is None]
    if missing:
        print(f"Installing missing packages: {', '.join(missing)} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")])


def free_port(preferred: int, host: str) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, port)) != 0:  # nothing is listening there
                return port
    raise SystemExit(f"No free port between {preferred} and {preferred + 19}. Use --port.")


def open_when_ready(url: str, open_browser: bool) -> None:
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{url}/health", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    else:
        return
    print(f"\nScam Shield is running at {url}  (press Ctrl+C to stop)\n")
    if open_browser:
        webbrowser.open(url)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--no-download", action="store_true", help="do not fetch the public SMS dataset before training")
    args = ap.parse_args()

    if sys.version_info < (3, 10):  # noqa: UP036 - deliberate guard for users on older Python
        raise SystemExit("Python 3.10 or newer is required.")
    ensure_dependencies()

    sys.path.insert(0, str(ROOT))
    from scamshield.predict import ScamShield

    if not ScamShield(MODEL).model_loaded:  # missing, unreadable, or built with another scikit-learn
        from scamshield.data import DEFAULT_PUBLIC

        if not DEFAULT_PUBLIC.exists() and not args.no_download:
            print("Downloading the public SMS Spam Collection (CC BY 4.0) to improve accuracy ...")
            subprocess.call([sys.executable, str(ROOT / "scripts" / "fetch_public_data.py")])  # non-fatal if it fails
        print("No usable trained model found. Training one now (takes a few seconds) ...")
        from scamshield import train_baseline

        sys.argv = ["train_baseline", "--no-gate"]
        train_baseline.main()

    import uvicorn

    port = free_port(args.port, args.host)
    if port != args.port:
        print(f"Port {args.port} is busy, using {port} instead.")
    url = f"http://{'localhost' if args.host in ('127.0.0.1', '0.0.0.0') else args.host}:{port}"
    threading.Thread(target=open_when_ready, args=(url, not args.no_browser), daemon=True).start()
    uvicorn.run("scamshield.api:app", host=args.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()

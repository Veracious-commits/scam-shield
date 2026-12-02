"""Download the UCI SMS Spam Collection into data/public/ (not committed to git).

Dataset: Almeida, T.A., Gomez Hidalgo, J.M. and Yamakami, A. (2011), "Contributions to the study of SMS spam
filtering: new collection and results". Hosted by the UCI Machine Learning Repository under CC BY 4.0, so
you must credit the authors if you redistribute or publish results that use it. This copy is fetched from
a public GitHub mirror (justmarkham/pycon-2016-tutorial).

It is ~5,500 English text messages from the UK and Singapore, collected in the 2000s: ham is mostly casual
chat and spam is mostly prize and premium-rate promotions. It is NOT Indian data and it contains no UPI,
KYC or digital-arrest scams. It helps the model stay calm about ordinary informal messages; it does not teach
it Indian fraud patterns.

    python scripts/fetch_public_data.py
"""

import sys
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/justmarkham/pycon-2016-tutorial/master/data/sms.tsv"
OUT = Path(__file__).resolve().parent.parent / "data" / "public" / "sms_spam.tsv"


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(URL, timeout=30) as r:
            data = r.read()
    except OSError as exc:
        print(f"Download failed ({exc}). Download sms.tsv manually from {URL} and save it as {OUT}")
        return 1
    OUT.write_bytes(data)
    lines = data.decode("utf-8", errors="replace").splitlines()
    print(f"Saved {len(lines)} messages to {OUT}")
    print("Reminder: CC BY 4.0. Credit Almeida, Gomez Hidalgo and Yamakami (2011) if you publish results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

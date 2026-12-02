"""Quick HTTP load test: concurrent POST /predict, reports throughput and latency percentiles.

    uvicorn scamshield.api:app --port 8000 &
    RATE_LIMIT_PER_MIN=0 ...   (start the server with the limiter off, or you will measure 429s)
    python scripts/loadtest.py --url http://localhost:8000 --concurrency 20 --requests 2000
"""

import argparse
import asyncio
import csv
import time
from pathlib import Path

import httpx

_CSV = Path(__file__).parent.parent / "tests" / "handwritten.csv"
with open(_CSV, encoding="utf-8") as _f:
    SAMPLES = [r["text"] for r in csv.DictReader(_f)]


async def worker(client: httpx.AsyncClient, url: str, n: int, offset: int, lat: list[float], codes: dict):
    for i in range(n):
        text = SAMPLES[(offset + i) % len(SAMPLES)]
        t0 = time.perf_counter()
        r = await client.post(f"{url}/predict", json={"text": text})
        lat.append((time.perf_counter() - t0) * 1000)
        codes[r.status_code] = codes.get(r.status_code, 0) + 1


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--concurrency", type=int, default=20)
    ap.add_argument("--requests", type=int, default=2000)
    args = ap.parse_args()
    per = args.requests // args.concurrency
    lat: list[float] = []
    codes: dict[int, int] = {}
    async with httpx.AsyncClient(timeout=30, limits=httpx.Limits(max_connections=args.concurrency)) as client:
        t0 = time.perf_counter()
        await asyncio.gather(*[worker(client, args.url, per, k * 7, lat, codes) for k in range(args.concurrency)])
        wall = time.perf_counter() - t0
    lat.sort()
    q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))]  # noqa: E731
    print(f"requests={len(lat)} concurrency={args.concurrency} wall={wall:.1f}s throughput={len(lat) / wall:.0f} req/s")
    print(f"latency ms  p50={q(.50):.1f}  p95={q(.95):.1f}  p99={q(.99):.1f}  max={lat[-1]:.1f}")
    print(f"status codes: {codes}")


if __name__ == "__main__":
    asyncio.run(main())

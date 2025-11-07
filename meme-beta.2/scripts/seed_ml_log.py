"""
Seed ML log with synthetic records for Beta.3.1 ETL testing.

Usage:
    python scripts/seed_ml_log.py --rows 200 --days 3
"""

import argparse
import json
import os
import random
import time
from datetime import datetime, timedelta

from core import config as CFG


def ensure_parent(path: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.exists(parent):
        os.makedirs(parent, exist_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=200)
    parser.add_argument("--days", type=int, default=3)
    args = parser.parse_args()

    out_file = getattr(CFG, "ML_LOG_FILE", "ml_features.jsonl")
    ensure_parent(out_file)

    now = int(time.time())
    start = now - args.days * 24 * 60 * 60

    mints = [
        "MintFAKE111111111111111111111111111111111111111",
        "MintFAKE222222222222222222222222222222222222222",
        "MintFAKE333333333333333333333333333333333333333",
    ]

    random.seed(42)

    with open(out_file, "a", encoding="utf-8") as f:
        for i in range(args.rows):
            ts = random.randint(start, now)
            mint = random.choice(mints)

            liq = max(1000, random.gauss(8000, 3000))
            vol15 = max(0, liq * random.uniform(0.2, 2.5))
            vol_ratio = vol15 / liq if liq else 0
            bs_ratio = min(3.0, max(0.3, random.gauss(1.2, 0.6)))
            fdv_liq = max(5, random.gauss(20, 10))
            holders_delta_15 = random.randint(-10, 50)
            top5 = min(90.0, max(10.0, random.gauss(35, 10)))
            pool_count = random.choice([1, 1, 1, 2])
            age_min = random.uniform(0, 30)
            score = max(0, min(100, random.gauss(50, 15)))

            rec = {
                "mint": mint,
                "timestamp": ts,
                "score": score,
                "age_min": age_min,
                "liq_usd": liq,
                "vol_pulse_15m": vol_ratio,
                "buy_sell_ratio_tx": bs_ratio,
                "fdv_to_liq": fdv_liq,
                "holders_delta_15m": holders_delta_15,
                "top5_pct": top5,
                "pool_count": pool_count,
                "regime": "FRESH" if age_min < 12 else ("YOUNG" if age_min < 30 else "OLD"),
            }

            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Seeded {args.rows} rows into {out_file}")


if __name__ == "__main__":
    main()


# runner.py - start scanners (newborn + trending) and post to Discord
import threading
import time
import requests

from core import config as CFG
from core import dex_poller
from core import trending


def _log(*a):
    print("[Runner]", *a, flush=True)


def _scanner_thread():
    dex_poller.loop(
        window_minutes=int(CFG.MAX_AGE_MIN),
        min_liq=int(CFG.MIN_LIQ_USD),
        min_mcap=int(CFG.MIN_MCAP_USD),
        min_score=int(CFG.MIN_SCORE),
    )


def main():
    print()
    _log("Starting bot...")
    _log("Mode: Scan new coins -> Score -> Post to Discord")
    print()

    CFG.print_config()
    if not getattr(CFG, "HELIUS_RPC", None):
        _log("ERROR: Helius RPC not set. Check .env for HELIUS_API_KEY or HELIUS_RPC.")
        return

    # Start newborn scanner
    t_scan = threading.Thread(target=_scanner_thread, daemon=True)
    t_scan.start()
    _log("Newborn scanner running...")

    # Start trending scanner (<= last 2h)
    if getattr(CFG, "TRENDING_ENABLED", False):
        t_trend = threading.Thread(
            target=lambda: trending.loop(CFG.TRENDING_MAX_AGE_MIN, CFG.MIN_SCORE),
            daemon=True,
        )
        t_trend.start()
        _log("Trending scanner running...")
    print()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        _log("Shutting down...")
        _log("Bye.")


if __name__ == "__main__":
    main()


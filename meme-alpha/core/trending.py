import time
from datetime import datetime, timezone
import requests

from .config import (
    MIN_SCORE,
    MIN_LIQ_USD,
    MIN_MCAP_USD,
    SCORE_REPOST_BUMP,
    TRENDING_MAX_AGE_MIN,
    TRENDING_POLL_SECONDS,
    FDV_LIQ_MAX,
    FDV_GRACE_MIN,
    MINT_SEEN_TTL_MIN,
    SKIP_BASE_MINTS,
    SKIP_SYMBOLS,
)
from . import scoring, notifier, store

DEX_TRENDING = "https://api.dexscreener.com/latest/dex/trending?filterChain=solana"


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _age_min(created_ms):
    if not created_ms:
        return None
    ts = datetime.fromtimestamp(created_ms/1000.0, tz=timezone.utc)
    return (datetime.now(timezone.utc) - ts).total_seconds() / 60.0


def _normalize_pair(p):
    base = p.get("baseToken") or {}
    return {
        "liq_usd": _to_float((p.get("liquidity") or {}).get("usd")),
        "mcap_usd": _to_float(p.get("fdv") or p.get("marketCap")),
        "symbol": base.get("symbol") or "UNKNOWN",
        "mint": base.get("address") or base.get("addressSol") or base.get("id") or "",
        "pair_url": p.get("url"),
        "age_min": _age_min(p.get("pairCreatedAt")),
        "txns": p.get("txns", {}),
        "volume": p.get("volume", {}),
    }


def _passes_filters(mk, age_min):
    reasons = []
    liq = _to_float(mk["liq_usd"]) or 0.0
    mc = _to_float(mk["mcap_usd"]) or 0.0
    if liq < MIN_LIQ_USD:
        reasons.append(f"liq ${int(liq):,} < ${int(MIN_LIQ_USD):,}")
    if mc and mc < MIN_MCAP_USD:
        reasons.append(f"mcap ${int(mc):,} < ${int(MIN_MCAP_USD):,}")
    if age_min > FDV_GRACE_MIN and mc > 0 and liq > 0:
        if (mc / liq) > FDV_LIQ_MAX:
            reasons.append(f"FDV/Liq {(mc/liq):.1f} > {FDV_LIQ_MAX}")
    return (len(reasons) == 0), reasons


def loop(max_age_min: float = None, min_score: float = None):
    """Poll DexScreener trending list and post promising newborns within last N minutes."""
    if max_age_min is None:
        max_age_min = TRENDING_MAX_AGE_MIN
    if min_score is None:
        min_score = MIN_SCORE

    print("\n" + "-"*70)
    print("DEXSCREENER TRENDING SCAN (<= last {}m)".format(int(max_age_min)))
    print("-"*70)

    while True:
        try:
            r = requests.get(DEX_TRENDING, timeout=20)
            r.raise_for_status()
            data = r.json()
            pairs = data.get("pairs") or data.get("data") or []
            if not pairs:
                time.sleep(TRENDING_POLL_SECONDS)
                continue

            count = 0
            for p in pairs:
                mk = _normalize_pair(p)
                mint = mk["mint"]
                sym = (mk["symbol"] or "").upper()
                age = mk["age_min"]

                if not mint or (mint in SKIP_BASE_MINTS) or (sym in SKIP_SYMBOLS):
                    continue
                if age is None or age > max_age_min:
                    continue
                if store.is_seen_mint_recent(mint, MINT_SEEN_TTL_MIN):
                    continue

                # Mark seen early to suppress repeated logs this cycle
                store.mark_seen_mint(mint)
                count += 1

                ok, reasons = _passes_filters(mk, age)
                if not ok:
                    print(f"[TREND] Skip {sym} {mint[:6]}..: {', '.join(reasons)}")
                    continue

                sc, parts = scoring.score(mk)
                if sc < min_score:
                    print(f"[TREND] Low score {sym}: {sc:.1f} < {min_score}")
                    continue

                ok_bump, last = store.should_post(mint, sc, SCORE_REPOST_BUMP)
                if not ok_bump:
                    print(f"[TREND] Already posted {sym} last={last}")
                    continue

                print(f"[TREND] POST {sym} age {age:.1f}m score {sc:.1f}")
                notifier.post(mk, sc, {
                    "liq": parts["liq"],
                    "mc": parts["mc"],
                    "age": parts["age"],
                    "ratio": parts["ratio"],
                })
                store.mark_posted(mint, sc)
                time.sleep(0.25)

            if count:
                print(f"[TREND] Checked {count} trending pairs")
        except Exception as e:
            print(f"[TREND] Error: {repr(e)}")

        time.sleep(TRENDING_POLL_SECONDS)


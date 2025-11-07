# core/dex_poller.py - Helius-based scanning of new Raydium pairs
import time
import requests
from datetime import datetime, timezone

from .config import (
    POLL_SECONDS,
    MIN_SCORE,
    MIN_LIQ_USD,
    MIN_MCAP_USD,
    MAX_AGE_MIN,
    SCORE_REPOST_BUMP,
    FDV_LIQ_MAX,
    FDV_GRACE_MIN,
    MINT_SEEN_TTL_MIN,
    REQUIRE_DS_AGE,
)
from . import helius, market as mkt, scoring, notifier, store
from .config import SKIP_BASE_MINTS, SKIP_SYMBOLS


def minutes_ago(ts):
    """Calculate minutes between timestamp and now"""
    return (datetime.now(timezone.utc) - ts).total_seconds() / 60.0


def _effective_thresholds(age_min: float):
    """Lower thresholds for brand new coins to avoid missing them."""
    min_liq = MIN_LIQ_USD
    min_mc = MIN_MCAP_USD

    # Super fresh (<= 1 min): Use 40% of normal thresholds
    if age_min <= 1.0:
        min_liq = MIN_LIQ_USD * 0.4
        min_mc = 0.0  # FDV often missing in first minute
    # Fresh (<= 2 min): Use 60% of normal thresholds
    elif age_min <= 2.0:
        min_liq = MIN_LIQ_USD * 0.6
        min_mc = 0.0

    return float(min_liq), float(min_mc)


def _passes_filters(mk: dict, age_min: float):
    """Check if coin passes anti-rug filters. Returns (ok, reasons)."""
    reasons = []
    min_liq, min_mc = _effective_thresholds(age_min)

    liq = float(mk["liq_usd"] or 0.0)
    mc = float(mk["mcap_usd"] or 0.0)

    if liq < min_liq:
        reasons.append(f"liq ${int(liq):,} < ${int(min_liq):,}")
    if mc and mc < min_mc:
        reasons.append(f"mcap ${int(mc):,} < ${int(min_mc):,}")
    # Skip FDV/Liq check during fresh grace period
    if age_min > FDV_GRACE_MIN and mc > 0 and liq > 0:
        if (mc / liq) > FDV_LIQ_MAX:
            reasons.append(f"FDV/Liq {(mc/liq):.1f} > {FDV_LIQ_MAX}")

    return (len(reasons) == 0), reasons


def loop(window_minutes=None, min_liq=None, min_mcap=None, min_score=None):
    """Scan Raydium via Helius, score new pairs, and post to Discord."""
    if window_minutes is None:
        window_minutes = MAX_AGE_MIN
    if min_liq is None:
        min_liq = MIN_LIQ_USD
    if min_mcap is None:
        min_mcap = MIN_MCAP_USD
    if min_score is None:
        min_score = MIN_SCORE

    # Print banner
    print("\n" + "=" * 70)
    print("HELIUS RAYDIUM SCANNER (Original Method)")
    print("=" * 70)
    print("Monitoring: Raydium AMM V4 via Helius RPC")
    print(f"Scan: Every {POLL_SECONDS}s | Age window: {window_minutes}m")
    print(f"Anti-rug: min liq ${min_liq:,} | min mcap ${min_mcap:,} | min score {min_score}")
    print("Fresh grace: First 1-2 minutes use relaxed thresholds")
    print("=" * 70 + "\n")

    cycle = 0

    while True:
        try:
            cycle += 1
            timestamp = datetime.now().strftime('%H:%M:%S')
            print(f"[CYCLE {cycle}] {timestamp}")

            # STEP 1: Get recent Raydium signatures from Helius
            sigs = helius.get_recent_signatures(limit=60)

            if not sigs:
                print("[SCAN] No signatures from Helius\n")
                time.sleep(POLL_SECONDS)
                continue

            print(f"[SCAN] Got {len(sigs)} Raydium signatures")

            # Track stats for this cycle
            stats = {
                'total_mints': 0,
                'fresh': 0,
                'new': 0,
                'passed_filters': 0,
                'passed_score': 0,
                'posted': 0
            }

            # STEP 2: Process each signature
            for s in sigs:
                sig = s["signature"]

                if store.is_seen(sig):
                    continue

                store.mark_seen(sig)

                # STEP 3: Get full transaction details
                tx = helius.get_tx(sig)
                if not tx:
                    continue

                # Get transaction timestamp
                tx_ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)

                # STEP 4: Extract ALL token mints from this transaction
                mints = helius.mints_from_tx(tx)
                stats['total_mints'] += len(mints)

                # STEP 5: Check each mint
                for mint in mints:
                    # Avoid obvious base/stable assets by mint id
                    if mint in SKIP_BASE_MINTS:
                        continue
                    # Get DexScreener market data
                    mk = mkt.fetch_market(mint)
                    if not mk:
                        continue
                    # Avoid base/stable assets by symbol
                    if (mk.get("symbol") or "").upper() in SKIP_SYMBOLS:
                        continue

                    # Calculate effective age
                    ds_age = mk["age_min"]
                    if REQUIRE_DS_AGE:
                        # Only accept pairs with known DexScreener creation age
                        if ds_age is None:
                            continue
                        age_eff = ds_age
                    else:
                        tx_age = minutes_ago(tx_ts)
                        age_eff = tx_age if ds_age is None else min(ds_age, tx_age)

                    # AGE FILTER: Only coins <= MAX_AGE_MIN
                    if age_eff > window_minutes:
                        continue

                    # Dedupe: don't rescan same mint for a while
                    if store.is_seen_mint_recent(mint, MINT_SEEN_TTL_MIN):
                        continue
                    # Mark as seen immediately so any early-exit doesn't cause spam
                    store.mark_seen_mint(mint)

                    stats['fresh'] += 1
                    if store.get_last_post(mint) is None:
                        stats['new'] += 1

                    symbol = mk["symbol"]
                    print(f"\n[NEW] {symbol} ({age_eff:.1f}m old)")
                    print(f"      Mint: {mint}")
                    print(f"      Liq: ${int(mk['liq_usd']):,} | MCap: ${int(mk['mcap_usd'] or 0):,}")

                    # STEP 6: Anti-rug filters
                    ok, reasons = _passes_filters(mk, age_eff)
                    if not ok:
                        print(f"      Failed filters: {', '.join(reasons)}")
                        continue

                    stats['passed_filters'] += 1

                    # STEP 7: Score the coin (0-100)
                    sc, parts = scoring.score(mk)
                    print(f"      Score: {sc:.1f} (liq:{parts['liq']} mc:{parts['mc']} age:{parts['age']} ratio:{parts['ratio']})")

                    if sc < min_score:
                        print(f"      Too low (need >= {min_score})")
                        continue

                    stats['passed_score'] += 1

                    # STEP 8: De-dupe check (don't re-post unless score improved by 10+)
                    ok_bump, last = store.should_post(mk["mint"], sc, SCORE_REPOST_BUMP)
                    if not ok_bump:
                        print(f"      Already posted (last score={last})")
                        continue

                    # STEP 9: POST TO DISCORD!
                    print("      POSTING!")

                    notifier.post(mk, sc, {
                        "liq": parts["liq"],
                        "mc": parts["mc"],
                        "age": parts["age"],
                        "ratio": parts["ratio"]
                    })

                    store.mark_posted(mk["mint"], sc)
                    stats['posted'] += 1

                    time.sleep(0.3)  # Be nice to APIs

                # End mints loop

            # Print cycle summary
            print(
                f"\n[SUMMARY] Mints:{stats['total_mints']} Fresh:{stats['fresh']} New:{stats['new']} "
                f"Passed:{stats['passed_filters']} Scored:{stats['passed_score']} Posted:{stats['posted']}\n"
            )

        except requests.exceptions.ReadTimeout:
            print("[ERROR] Helius timeout; retrying next tick\n")
        except Exception as e:
            print(f"[ERROR] {repr(e)}\n")

        time.sleep(POLL_SECONDS)

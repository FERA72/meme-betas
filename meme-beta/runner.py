# runner.py
# Main bot - continuously watches for new tokens and posts to Discord
import os
import time
import requests
from datetime import datetime, timezone

from core import config as CFG
from core import helius, market as mkt, scoring, notifier, store, analytics
from core.extract import mints_from_tx

# === Tunables (can override in .env) ===
MIN_SCORE = float(os.getenv("MIN_SCORE", "40"))  # LOWERED FROM 50 FOR TESTING
SCORE_REPOST_BUMP = float(getattr(CFG, "SCORE_REPOST_BUMP", 10))
MAX_AGE_MIN = float(getattr(CFG, "MAX_AGE_MIN", 30))  # INCREASED FROM 5 FOR TESTING
POLL_SECONDS = int(getattr(CFG, "POLL_SECONDS", 20))
MIN_LIQ_USD_BASE = float(getattr(CFG, "MIN_LIQ_USD", 5000))  # LOWERED FROM 15000
MIN_MCAP_USD_BASE = float(getattr(CFG, "MIN_MCAP_USD", 0))  # DISABLED FOR TESTING
FDV_LIQ_MAX = float(os.getenv("FDV_LIQ_MAX", "200"))  # RELAXED FROM 80

# Fresh grace periods - lower thresholds for brand new tokens
FRESH_GRACE_MIN = float(os.getenv("FRESH_GRACE_MIN", "10"))  # INCREASED TO 10 MIN
FRESH_LIQ_FACTOR = float(os.getenv("FRESH_LIQ_FACTOR", "0.3"))  # 30% of min liq
SUPER_FRESH_MIN = float(os.getenv("SUPER_FRESH_MIN", "5"))  # 5 min
SUPER_FRESH_FACTOR = float(os.getenv("SUPER_FRESH_FACTOR", "0.2"))  # 20% of min liq

def minutes_ago(ts):
    """Calculate how many minutes ago a timestamp was"""
    return (datetime.now(timezone.utc) - ts).total_seconds() / 60.0

def _effective_thresholds(age_min: float):
    """
    Calculate effective liquidity and market cap thresholds based on token age.
    Very fresh tokens get easier gates so we don't miss new launches.
    """
    min_liq = MIN_LIQ_USD_BASE
    min_mc = MIN_MCAP_USD_BASE
    
    # Super fresh (under 5 minutes) - use 20% of normal liq, ignore mcap
    if age_min <= SUPER_FRESH_MIN:
        min_liq = MIN_LIQ_USD_BASE * SUPER_FRESH_FACTOR
        min_mc = 0.0
    # Fresh (under 10 minutes) - use 30% of normal liq, ignore mcap
    elif age_min <= FRESH_GRACE_MIN:
        min_liq = MIN_LIQ_USD_BASE * FRESH_LIQ_FACTOR
        min_mc = 0.0
    
    return float(min_liq), float(min_mc)

def _passes_filters(mk: dict, age_min: float):
    """
    Apply dynamic filters based on token age.
    Returns (passes_bool, list_of_fail_reasons).
    """
    reasons = []
    min_liq, min_mc = _effective_thresholds(age_min)
    
    liq = float(mk["liq_usd"] or 0.0)
    mc = float(mk["mcap_usd"] or 0.0)
    
    # Check minimum liquidity
    if liq < min_liq:
        reasons.append(f"liq ${int(liq):,} < ${int(min_liq):,}")
    
    # Check minimum market cap
    if mc and mc < min_mc:
        reasons.append(f"mcap ${int(mc):,} < ${int(min_mc):,}")
    
    # Check FDV/Liquidity ratio (high ratio = rug risk)
    if mc > 0 and liq > 0 and (mc / liq) > FDV_LIQ_MAX:
        reasons.append(f"FDV/Liq {(mc/liq):.1f} > {FDV_LIQ_MAX}")
    
    return (len(reasons) == 0), reasons

def helius_loop():
    """
    Main loop - polls Helius for new Raydium transactions and evaluates tokens.
    NOW PRIORITIZES NEWEST TRANSACTIONS FIRST!
    """
    print("[Helius] loop started.")
    print(f"[Config] MIN_SCORE={MIN_SCORE}, MAX_AGE={MAX_AGE_MIN}m, MIN_LIQ=${MIN_LIQ_USD_BASE:,}")
    print(f"[Config] Fresh grace: <{FRESH_GRACE_MIN}m uses {FRESH_LIQ_FACTOR*100:.0f}% liq threshold")
    print(f"[Config] Super fresh: <{SUPER_FRESH_MIN}m uses {SUPER_FRESH_FACTOR*100:.0f}% liq threshold")
    print(f"[Config] FDV_LIQ_MAX={FDV_LIQ_MAX}")
    
    while True:
        try:
            # Get recent Raydium transactions - INCREASED LIMIT TO GET MORE
            sigs = helius.get_recent_signatures(limit=100)
            
            # CRITICAL FIX: Process signatures in chronological order (newest first)
            # Helius returns newest first, so we DON'T reverse - keep as is
            
            total_mints = kept_age = kept_liq = kept_score = posted = 0
            seen_mints_this_tick = set()
            
            print(f"\n[tick] Processing {len(sigs)} signatures (newest first)...")
            
            for idx, s in enumerate(sigs):
                sig = s["signature"]
                
                # Skip if we've already processed this transaction
                if store.is_seen(sig):
                    continue
                store.mark_seen(sig)
                
                # Get full transaction details
                tx = helius.get_tx(sig)
                if not tx:
                    continue
                    
                tx_ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)
                tx_age = minutes_ago(tx_ts)
                
                # Extract all mints mentioned in this transaction
                mints = mints_from_tx(tx)
                total_mints += len(mints)
                
                if idx < 5 and mints:  # Show first 5 transactions for debugging
                    print(f"  TX #{idx+1} age={tx_age:.1f}m, mints={len(mints)}")
                
                for mint in mints:
                    # Skip if we already checked this mint in this tick
                    if mint in seen_mints_this_tick:
                        continue
                    seen_mints_this_tick.add(mint)
                    
                    # Fetch market data from DexScreener
                    mk = mkt.fetch_market(mint)
                    if not mk:
                        continue
                    
                    # Calculate effective age (use minimum of DexScreener age and tx age)
                    ds_age = mk["age_min"]
                    age_eff = tx_age if ds_age is None else min(ds_age, tx_age)
                    
                    # SHOW ALL CANDIDATES WITH AGES
                    if age_eff <= MAX_AGE_MIN:
                        print(f"    → {mk['symbol']} age={age_eff:.1f}m liq=${int(mk['liq_usd']):,} mc=${int(mk['mcap_usd'] or 0):,}")
                    
                    # Filter by age
                    if age_eff > MAX_AGE_MIN:
                        continue
                    kept_age += 1
                    
                    # Apply liquidity and market cap filters
                    ok, reasons = _passes_filters(mk, age_eff)
                    if not ok:
                        print(f"      ✗ REJECTED: {'; '.join(reasons)}")
                        continue
                    kept_liq += 1
                    
                    # Calculate score
                    sc, parts = scoring.score(mk)
                    print(f"      ✓ PASSED FILTERS - Score={sc}")
                    
                    if sc < MIN_SCORE:
                        print(f"      ✗ Score {sc} < {MIN_SCORE}")
                        continue
                    kept_score += 1
                    
                    # Check if we should post (new or score improved enough)
                    ok_bump, last = store.should_post(mk["mint"], sc, SCORE_REPOST_BUMP)
                    if not ok_bump:
                        print(f"      ✗ Already posted with score {last}")
                        continue
                    
                    # Record signal to database for analytics
                    sid = analytics.record_signal(mk, sc, parts)
                    
                    # Post to Discord
                    notifier.post(mk, sc, {
                        "liq": parts["liq"],
                        "mc": parts["mc"],
                        "age": parts["age"],
                        "ratio": parts["ratio"]
                    })
                    
                    # Mark as posted
                    store.mark_posted(mk["mint"], sc)
                    
                    print(f"      ✅ POSTED! {mk['symbol']} score={sc} liq=${int(mk['liq_usd']):,} age={age_eff:.1f}m (sid={sid})")
                    posted += 1
                    
                    # Stop after posting 3 in one tick
                    if posted >= 3:
                        break
                
                if posted >= 3:
                    break
            
            # Print summary of this tick
            print(f"[Summary] sigs={len(sigs)} mints={total_mints} fresh(<{MAX_AGE_MIN}m)={kept_age} passed_filters={kept_liq} score≥{MIN_SCORE}={kept_score} POSTED={posted}")
            
        except requests.exceptions.ReadTimeout:
            print("[Helius] timeout; retrying next tick")
        except Exception as e:
            print("[Helius] error:", repr(e))
            import traceback
            traceback.print_exc()
        
        # Wait before next poll
        time.sleep(POLL_SECONDS)

def main():
    print("=" * 80)
    print("[Runner] FreshBot started - PRIORITIZING NEWEST COINS!")
    print(f"[Runner] DRY_RUN={CFG.DRY_RUN} (set to 0 in .env to actually post)")
    print("=" * 80)
    helius_loop()

if __name__ == "__main__":
    main()

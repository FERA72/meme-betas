# scripts/scan_recent.py
# Quick burst scan - check recent Raydium activity and post immediately
# NOW PRIORITIZES NEWEST COINS FIRST!
import os
import time
import argparse
from datetime import datetime, timezone

from core import config as CFG
from core.helius import get_recent_signatures, get_tx
from core.extract import mints_from_tx
from core import market as mkt, scoring, notifier, store, analytics

# Load defaults from config/env - RELAXED FOR TESTING
DEF_MIN_SCORE = float(os.getenv("MIN_SCORE", "30"))  # LOWERED
SCORE_REPOST_BUMP = float(getattr(CFG, "SCORE_REPOST_BUMP", 10))
MAX_AGE_MIN = float(getattr(CFG, "MAX_AGE_MIN", 60))  # INCREASED TO 60 MIN
MIN_LIQ_USD_BASE = float(getattr(CFG, "MIN_LIQ_USD", 2000))  # LOWERED
MIN_MCAP_USD_BASE = float(getattr(CFG, "MIN_MCAP_USD", 0))  # DISABLED
FDV_LIQ_MAX = float(os.getenv("FDV_LIQ_MAX", "300"))  # VERY RELAXED
FRESH_GRACE_MIN = float(os.getenv("FRESH_GRACE_MIN", "20"))
FRESH_LIQ_FACTOR = float(os.getenv("FRESH_LIQ_FACTOR", "0.2"))
SUPER_FRESH_MIN = float(os.getenv("SUPER_FRESH_MIN", "10"))
SUPER_FRESH_FACTOR = float(os.getenv("SUPER_FRESH_FACTOR", "0.1"))

def minutes_ago(ts):
    """Calculate how many minutes ago a timestamp was"""
    return (datetime.now(timezone.utc) - ts).total_seconds() / 60.0

def _effective_thresholds(age_min: float):
    """Calculate effective thresholds based on token age"""
    min_liq = MIN_LIQ_USD_BASE
    min_mc = MIN_MCAP_USD_BASE
    
    if age_min <= SUPER_FRESH_MIN:
        min_liq = MIN_LIQ_USD_BASE * SUPER_FRESH_FACTOR
        min_mc = 0.0
    elif age_min <= FRESH_GRACE_MIN:
        min_liq = MIN_LIQ_USD_BASE * FRESH_LIQ_FACTOR
        min_mc = 0.0
    
    return float(min_liq), float(min_mc)

def _passes_filters(mk: dict, age_min: float):
    """Apply dynamic filters based on token age"""
    reasons = []
    min_liq, min_mc = _effective_thresholds(age_min)
    
    liq = float(mk["liq_usd"] or 0.0)
    mc = float(mk["mcap_usd"] or 0.0)
    
    if liq < min_liq:
        reasons.append(f"liq ${int(liq):,} < ${int(min_liq):,}")
    if mc and mc < min_mc:
        reasons.append(f"mcap ${int(mc):,} < ${int(min_mc):,}")
    if mc > 0 and liq > 0 and (mc / liq) > FDV_LIQ_MAX:
        reasons.append(f"FDV/Liq {(mc/liq):.1f} > {FDV_LIQ_MAX}")
    
    return (len(reasons) == 0), reasons

def main():
    """
    Scan recent Raydium activity and post qualified tokens immediately.
    PRIORITIZES NEWEST COINS FIRST!
    """
    ap = argparse.ArgumentParser(description="Scan recent Raydium transactions for new tokens")
    ap.add_argument("--limit", type=int, default=300, help="Number of recent signatures to scan")
    ap.add_argument("--min-score", type=float, default=DEF_MIN_SCORE, help="Minimum score to post")
    ap.add_argument("--max-posts", type=int, default=5, help="Maximum number of tokens to post")
    ap.add_argument("--verbose", action="store_true", help="Print detailed progress")
    args = ap.parse_args()
    
    print(f"[scan] Fetching {args.limit} Raydium signatures (newest first)...")
    print(f"[scan] MAX_AGE={MAX_AGE_MIN}m, MIN_LIQ=${MIN_LIQ_USD_BASE:,}, MIN_SCORE={args.min_score}")
    
    sigs = get_recent_signatures(limit=args.limit)
    print(f"[scan] Got {len(sigs)} signatures")
    
    # KEEP ORIGINAL ORDER (newest first from Helius)
    posted = 0
    seen_mints = set()
    checked = 0
    
    for i, s in enumerate(sigs, 1):
        if posted >= args.max_posts:
            break
        
        sig = s["signature"]
        if args.verbose:
            print(f"[scan] {i}/{len(sigs)} tx {sig[:10]}…")
        
        # Get transaction details
        tx = get_tx(sig)
        if not tx:
            continue
            
        tx_ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)
        tx_age = minutes_ago(tx_ts)
        
        # Extract all mints from transaction
        mints = mints_from_tx(tx)
        if args.verbose and mints:
            print(f"       TX age={tx_age:.1f}m, found {len(mints)} mints")
        
        for mint in mints:
            if posted >= args.max_posts:
                break
            
            if mint in seen_mints:
                continue
            seen_mints.add(mint)
            
            # Get market data
            mk = mkt.fetch_market(mint)
            if not mk:
                if args.verbose:
                    print(f"       {mint[:8]}… no Dex data")
                continue
            
            checked += 1
            
            # Calculate effective age
            ds_age = mk["age_min"]
            age_eff = tx_age if ds_age is None else min(ds_age, tx_age)
            
            # Show what we found
            print(f"  → {mk['symbol']} age={age_eff:.1f}m liq=${int(mk['liq_usd']):,} mc=${int(mk['mcap_usd'] or 0):,}")
            
            # Check age limit
            if age_eff > MAX_AGE_MIN:
                if args.verbose:
                    print(f"       too old: {age_eff:.1f}m > {MAX_AGE_MIN}m")
                continue
            
            # Check filters
            ok, reasons = _passes_filters(mk, age_eff)
            if not ok:
                if args.verbose:
                    print(f"       fails: {'; '.join(reasons)}")
                continue
            
            # Calculate score
            sc, parts = scoring.score(mk)
            print(f"    ✓ PASSED - Score={sc}")
            
            if sc < args.min_score:
                if args.verbose:
                    print(f"       score {sc} < {args.min_score}")
                continue
            
            # Check if we should post (de-dupe by score improvement)
            ok_bump, last = store.should_post(mk["mint"], sc, SCORE_REPOST_BUMP)
            if not ok_bump:
                if args.verbose:
                    print(f"       skip bump: {sc} < last+{SCORE_REPOST_BUMP} (last={last})")
                continue
            
            # Record to database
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
            
            print(f"    ✅ POSTED! {mk['symbol']} score={sc} | liq=${int(mk['liq_usd']):,} | age={age_eff:.1f}m | (last={last}) sid={sid}")
            print(f"    🔗 {mk['pair_url']}")
            posted += 1
            time.sleep(0.5)  # Be nice to APIs
    
    print(f"\n[scan] Done! Checked {checked} mints, posted {posted} token(s).")
    if posted == 0:
        print("[scan] No tokens met criteria. Try:")
        print("       - Lower --min-score (e.g., --min-score 20)")
        print("       - Increase --limit (e.g., --limit 500)")

if __name__ == "__main__":
    main()

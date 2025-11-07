# core/filters.py
# Filter rules for token quality checks
from .config import MIN_LIQ_USD, MIN_MCAP_USD, MAX_AGE_MIN

def hard_filters(m):
    """
    Apply hard filter rules to a market data dict.
    Returns (is_rejected, list_of_reasons).
    
    Checks:
    - Liquidity meets minimum threshold
    - Market cap meets minimum threshold  
    - Age is within max age limit
    - FDV/Liquidity ratio is not too high (rug risk)
    """
    reasons = []
    
    # Extract values
    liq = m["liq_usd"]
    mc = m["mcap_usd"] or 0
    age = m["age_min"]
    
    # Check minimum liquidity
    if liq < MIN_LIQ_USD:
        reasons.append(f"Low liq ${int(liq):,} < {int(MIN_LIQ_USD):,}")
    
    # Check minimum market cap
    if mc and mc < MIN_MCAP_USD:
        reasons.append(f"Low mcap ${int(mc):,} < {int(MIN_MCAP_USD):,}")
    
    # Check maximum age
    if age is not None and age > MAX_AGE_MIN:
        reasons.append(f"Too old {age:.1f}m > {MAX_AGE_MIN}m")
    
    # Check FDV/Liquidity ratio (high ratio = potential rug)
    if liq > 0 and mc > 0 and (mc / liq) > 80:
        reasons.append(f"FDV/Liq {mc/liq:.1f} too high")
    
    # Return True if any filter failed
    return (len(reasons) > 0, reasons)

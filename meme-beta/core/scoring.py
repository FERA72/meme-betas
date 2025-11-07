# core/scoring.py
# Scoring algorithm for ranking tokens
from .config import MAX_AGE_MIN

def score(m):
    """
    Score a token from 0-100 based on multiple factors.
    
    Components (max points):
    - Liquidity (40 pts): Higher liquidity = better
    - Market Cap (25 pts): Sweet spot between $100k - $2.5M
    - Age (25 pts): Newer = better, within MAX_AGE_MIN
    - FDV/Liq Ratio (10 pts): Lower ratio = better (less rug risk)
    
    Returns: (total_score, breakdown_dict)
    """
    liq = m["liq_usd"]
    mc = m["mcap_usd"] or 0
    age = m["age_min"]
    
    # === Liquidity Score (0-40 pts) ===
    # 0 at $0, 40 at $80k+
    liq_pts = 40 * min(liq / 80000.0, 1.0)
    
    # === Market Cap Score (0-25 pts) ===
    if mc == 0:
        mc_pts = 0
    elif mc < 100_000:
        # Scale up to 5 pts as we approach $100k
        mc_pts = 5 * (mc / 100_000.0)
    elif mc <= 2_500_000:
        # Sweet spot: $100k - $2.5M gets 5-25 pts
        mc_pts = 5 + 20 * ((mc - 100_000) / 2_400_000)
    else:
        # Too high FDV: penalize above $2.5M
        mc_pts = max(0.0, 25 - ((mc - 2_500_000) / 2_500_000) * 10)
    
    # === Age Score (0-25 pts) ===
    # Newer is better: 25 pts at 0 min, 0 pts at MAX_AGE_MIN
    if age is None:
        age_pts = 10  # Unknown age gets middle score
    else:
        age_pts = max(0.0, 25.0 * (1.0 - (age / MAX_AGE_MIN)))
    
    # === FDV/Liquidity Ratio Score (0-10 pts) ===
    # Lower ratio = healthier market
    ratio = (mc / liq) if (liq > 0 and mc > 0) else 9999
    if ratio == 9999:
        ratio_pts = 0
    elif ratio < 20:
        ratio_pts = 10
    elif ratio < 40:
        ratio_pts = 6
    elif ratio < 60:
        ratio_pts = 3
    else:
        ratio_pts = 0
    
    # Calculate total score
    total = round(liq_pts + mc_pts + age_pts + ratio_pts, 1)
    
    # Return score and breakdown
    return total, {
        "liq": round(liq_pts, 1),
        "mc": round(mc_pts, 1),
        "age": round(age_pts, 1),
        "ratio": round(ratio_pts, 1)
    }

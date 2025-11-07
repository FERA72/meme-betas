# core/scoring.py
# Regime-aware scoring with logistic transforms
import math
from typing import Dict, Tuple, Optional
from .config import (
    FRESH_MAX_AGE, YOUNG_MAX_AGE,
    VOLPULSE_MIN, VOLPULSE_MAX,
    BUYSELL_RATIO_MIN, FDV_LIQ_MAX
)

def logistic(x: float, mid: float, k: float) -> float:
    """
    Logistic (sigmoid) transform to create smooth S-curves.
    Avoids linear cliffs in scoring.
    
    Args:
        x: Input value
        mid: Midpoint (inflection point of curve)
        k: Steepness (higher = steeper transition)
    
    Returns:
        Value between 0 and 1
    """
    try:
        return 1.0 / (1.0 + math.exp(-k * (x - mid)))
    except (OverflowError, ValueError):
        return 0.0 if x < mid else 1.0

def calculate_volpulse(features: Dict) -> float:
    """
    VolPulse: Volume (15m) relative to Liquidity
    Target range: 1.0 - 2.5 for fresh plays
    """
    vol_15m = features.get("vol_m15_usd", 0)
    liq = max(features.get("liq_usd", 1), 1)
    return vol_15m / liq

def calculate_buysell_ratio(features: Dict) -> float:
    """
    Buy/Sell pressure ratio.
    Uses 15m window for fresh, h1 for young.
    Capped at 3.0 to avoid outliers.
    """
    buys = max(features.get("buys_m15", 0), 1)
    sells = max(features.get("sells_m15", 1), 1)
    ratio = buys / sells
    return min(ratio, 3.0)

def calculate_vol_liq_ratio(features: Dict) -> float:
    """
    24h Volume to Liquidity ratio.
    Used in Young regime.
    """
    vol_24h = features.get("vol_h24_usd", 0)
    liq = max(features.get("liq_usd", 1), 1)
    return vol_24h / liq

def calculate_fdv_liq_ratio(features: Dict) -> float:
    """FDV to Liquidity ratio (lower is better)"""
    mc = features.get("mcap_usd", 0)
    liq = max(features.get("liq_usd", 1), 1)
    if mc == 0:
        return 0
    return mc / liq

def score_fresh_regime(features: Dict) -> Tuple[float, Dict]:
    """
    FRESH Regime Scoring (≤ 12 minutes old)
    
    Weights:
    - 35% VolPulse (15m activity)
    - 25% Liquidity (size/stability)
    - 20% Buy/Sell Ratio (momentum)
    - 10% FDV/Liq Safety (rug check)
    - 10% Holder Growth (interest)
    
    Returns:
        (total_score, breakdown_dict)
    """
    # Calculate features
    volpulse = calculate_volpulse(features)
    buysell = calculate_buysell_ratio(features)
    fdv_liq = calculate_fdv_liq_ratio(features)
    liq = features.get("liq_usd", 0)
    holder_delta = features.get("holder_delta_15m", 0)
    
    # VolPulse: 35 points (target 1.0-2.5×)
    points_volpulse = 35 * logistic(volpulse, mid=1.5, k=2.0)
    
    # Liquidity: 25 points (sweet spot ~$15k)
    points_liq = 25 * logistic(liq, mid=15000, k=0.0001)
    
    # Buy/Sell: 20 points (target >1.2×)
    points_buysell = 20 * logistic(buysell, mid=1.5, k=1.5)
    
    # FDV/Liq Safety: 10 points (lower is better, penalize >200)
    # Invert so lower FDV/Liq gets more points
    safety_score = 200 - min(fdv_liq, 500)
    points_fdvliq = 10 * logistic(safety_score, mid=100, k=0.03)
    
    # Holder Growth: 10 points (positive growth good)
    points_holders = 10 * logistic(holder_delta, mid=10, k=0.2)
    
    total = points_volpulse + points_liq + points_buysell + points_fdvliq + points_holders
    
    breakdown = {
        "volpulse": round(points_volpulse, 1),
        "liq": round(points_liq, 1),
        "buysell": round(points_buysell, 1),
        "safety": round(points_fdvliq, 1),
        "holders": round(points_holders, 1),
    }
    
    return round(total, 1), breakdown

def score_young_regime(features: Dict) -> Tuple[float, Dict]:
    """
    YOUNG Regime Scoring (12-30 minutes old)
    
    Weights:
    - 30% Vol24h/Liq (sustained activity)
    - 25% Liquidity (stability)
    - 15% Buy/Sell Ratio (continued momentum)
    - 15% Holder Growth (growing interest)
    - 15% FDV/Liq Safety (rug check)
    
    Returns:
        (total_score, breakdown_dict)
    """
    # Calculate features
    vol_liq = calculate_vol_liq_ratio(features)
    buysell = calculate_buysell_ratio(features)
    fdv_liq = calculate_fdv_liq_ratio(features)
    liq = features.get("liq_usd", 0)
    holder_delta = features.get("holder_delta_15m", 0)
    
    # Vol24h/Liq: 30 points (target ~2.0×)
    points_volliq = 30 * logistic(vol_liq, mid=2.0, k=1.0)
    
    # Liquidity: 25 points (sweet spot ~$20k for young)
    points_liq = 25 * logistic(liq, mid=20000, k=0.00008)
    
    # Buy/Sell: 15 points (target >1.3×)
    points_buysell = 15 * logistic(buysell, mid=1.3, k=1.2)
    
    # Holder Growth: 15 points (sustained growth)
    points_holders = 15 * logistic(holder_delta, mid=15, k=0.15)
    
    # FDV/Liq Safety: 15 points
    safety_score = 200 - min(fdv_liq, 500)
    points_fdvliq = 15 * logistic(safety_score, mid=120, k=0.025)
    
    total = points_volliq + points_liq + points_buysell + points_holders + points_fdvliq
    
    breakdown = {
        "vol_liq": round(points_volliq, 1),
        "liq": round(points_liq, 1),
        "buysell": round(points_buysell, 1),
        "holders": round(points_holders, 1),
        "safety": round(points_fdvliq, 1),
    }
    
    return round(total, 1), breakdown

def determine_regime(age_min: Optional[float]) -> str:
    """
    Determine scoring regime based on token age.
    
    Returns:
        "FRESH" (≤12 min) or "YOUNG" (12-30 min) or "OLD" (>30 min)
    """
    if age_min is None:
        return "UNKNOWN"
    
    if age_min <= FRESH_MAX_AGE:
        return "FRESH"
    elif age_min <= YOUNG_MAX_AGE:
        return "YOUNG"
    else:
        return "OLD"

def score_token(features: Dict) -> Tuple[float, Dict, str]:
    """
    Score a token using regime-aware algorithm.
    
    Args:
        features: Dict with all market features
    
    Returns:
        (score, breakdown, regime)
    """
    age_min = features.get("age_min")
    regime = determine_regime(age_min)
    
    if regime == "FRESH":
        score, breakdown = score_fresh_regime(features)
    elif regime == "YOUNG":
        score, breakdown = score_young_regime(features)
    else:
        # Old or unknown - use young regime as fallback
        score, breakdown = score_young_regime(features)
    
    return score, breakdown, regime

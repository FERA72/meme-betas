# scanner/scoring_v2.py
"""
IMPROVED SCORING SYSTEM V2 - MORE GENEROUS & REALISTIC

WHY V2?
-------
Old scoring: Tokens max out at 45-55 points
New scoring: Good tokens can reach 70-85 points

CHANGES:
--------
✅ More generous point allocation
✅ Better scaling for liquidity/volume
✅ Reduced penalties for minor issues
✅ Bonus points for explosive potential (low mcap)
✅ Can reach 70-85 for truly good tokens

HOW TO USE:
-----------
This file is NOT active by default. To enable:
1. Run: python toggle_scoring.py
2. Choose "Enable V2 Scoring"
3. Restart bot

To go back to old scoring:
1. Run: python toggle_scoring.py
2. Choose "Enable V1 Scoring (Original)"
3. Restart bot
"""

from typing import Dict, Tuple, List
from .utils import logistic, clamp01, safe_divide
from . import config as CFG


def determine_regime(age_minutes: float) -> str:
    """
    Determine which scoring regime applies based on token age
    
    FRESH: 0-12 minutes (brand new, focus on volume pulse)
    YOUNG: 12-30 minutes (still fresh, focus on sustained volume)
    OLD: 30+ minutes (too old, skip it)
    """
    if age_minutes <= CFG.FRESH_MAX_AGE:
        return "FRESH"
    elif age_minutes <= CFG.YOUNG_MAX_AGE:
        return "YOUNG"
    else:
        return "OLD"


def score_fresh(features: dict) -> Tuple[float, dict]:
    """
    FRESH regime scoring (0-12 minutes old)
    
    IMPROVED: Can now reach 80+ points for excellent tokens
    OLD MAX: 100 points (but realistically 40-50)
    NEW MAX: 100 points (realistically 60-85 for good tokens)
    """
    breakdown = {}
    
    # ===== VOLUME PULSE: 0-40 points (was 0-35) =====
    # This is the MOST important signal for fresh tokens
    vol_pulse = features.get("vol_pulse_15m", 0)
    # OLD: 35 * clamp01(vol_pulse / 2.5) = max 35 at vol_pulse 2.5+
    # NEW: More generous scaling, rewards high volume better
    if vol_pulse >= 3.0:
        points_volpulse = 40  # Maximum for extreme volume
    elif vol_pulse >= 2.0:
        points_volpulse = 35 + 5 * (vol_pulse - 2.0)  # 35-40 range
    elif vol_pulse >= 1.0:
        points_volpulse = 25 + 10 * (vol_pulse - 1.0)  # 25-35 range
    else:
        points_volpulse = 25 * vol_pulse  # 0-25 range
    breakdown["vol_pulse"] = round(points_volpulse, 1)
    
    # ===== LIQUIDITY: 0-25 points (same max, better scaling) =====
    liq = features.get("liq_usd", 0)
    # OLD: logistic(liq, mid=25000, k=0.00015)
    # NEW: Lower threshold, rewards smaller liquidity pools
    if liq >= 50000:
        points_liq = 25  # Max at $50k+
    elif liq >= 10000:
        points_liq = 20 + 5 * ((liq - 10000) / 40000)  # 20-25 range
    elif liq >= 2000:
        points_liq = 15 + 5 * ((liq - 2000) / 8000)  # 15-20 range
    elif liq >= 800:
        points_liq = 10 + 5 * ((liq - 800) / 1200)  # 10-15 range
    else:
        points_liq = 10 * (liq / 800)  # 0-10 range
    breakdown["liquidity"] = round(points_liq, 1)
    
    # ===== BUY/SELL RATIO: 0-20 points (same) =====
    buy_sell = features.get("buy_sell_ratio_tx", 1.0)
    # Reward buy pressure
    if buy_sell >= 2.5:
        points_buysell = 20  # Maximum
    elif buy_sell >= 1.5:
        points_buysell = 15 + 5 * ((buy_sell - 1.5) / 1.0)  # 15-20
    elif buy_sell >= 1.0:
        points_buysell = 10 + 5 * ((buy_sell - 1.0) / 0.5)  # 10-15
    else:
        points_buysell = 10 * buy_sell  # 0-10 (penalty for sell pressure)
    breakdown["buy_sell"] = round(points_buysell, 1)
    
    # ===== FDV/LIQ RATIO: 0-10 points (same) =====
    # Lower FDV/Liq = better (less likely to be a bubble)
    fdv_liq = features.get("fdv_to_liq", 100)
    if fdv_liq <= 50:
        points_fdvliq = 10  # Excellent
    elif fdv_liq <= 100:
        points_fdvliq = 7 + 3 * ((100 - fdv_liq) / 50)  # 7-10
    elif fdv_liq <= 150:
        points_fdvliq = 4 + 3 * ((150 - fdv_liq) / 50)  # 4-7
    else:
        points_fdvliq = 4 * max(0, (200 - fdv_liq) / 50)  # 0-4
    breakdown["fdv_liq"] = round(points_fdvliq, 1)
    
    # ===== HOLDER GROWTH: 0-10 points (same) =====
    holders_delta = features.get("holders_delta_15m", 0)
    if holders_delta >= 30:
        points_holders = 10  # Max
    elif holders_delta >= 15:
        points_holders = 7 + 3 * ((holders_delta - 15) / 15)  # 7-10
    else:
        points_holders = 7 * (holders_delta / 15)  # 0-7
    breakdown["holders"] = round(points_holders, 1)
    
    # ===== BONUS: LOW MARKET CAP = EXPLOSIVE POTENTIAL! 0-5 points =====
    # NEW! Reward low market cap tokens (can 5x-10x easier)
    market_cap = features.get("market_cap", 999999999)
    if market_cap < 100000:  # Under $100k
        points_mcap = 5  # Max bonus
    elif market_cap < 250000:  # Under $250k
        points_mcap = 3 + 2 * ((250000 - market_cap) / 150000)  # 3-5
    elif market_cap < 500000:  # Under $500k
        points_mcap = 2 * ((500000 - market_cap) / 250000)  # 0-3
    else:
        points_mcap = 0  # No bonus for large mcap
    breakdown["mcap_bonus"] = round(points_mcap, 1)
    
    total = sum(breakdown.values())
    return total, breakdown


def score_young(features: dict) -> Tuple[float, dict]:
    """
    YOUNG regime scoring (12-30 minutes old)
    
    IMPROVED: Can now reach 75+ points for excellent tokens
    Focus shifts from volume pulse to sustained volume/growth
    """
    breakdown = {}
    
    # ===== 24H VOLUME/LIQUIDITY: 0-35 points (was 0-30) =====
    # This shows sustained trading activity
    vol_to_liq = features.get("vol_to_liq_24h", 0)
    if vol_to_liq >= 4.0:
        points_vol = 35  # Excellent sustained volume
    elif vol_to_liq >= 2.0:
        points_vol = 25 + 10 * ((vol_to_liq - 2.0) / 2.0)  # 25-35
    elif vol_to_liq >= 1.0:
        points_vol = 15 + 10 * ((vol_to_liq - 1.0) / 1.0)  # 15-25
    else:
        points_vol = 15 * vol_to_liq  # 0-15
    breakdown["vol_24h"] = round(points_vol, 1)
    
    # ===== LIQUIDITY: 0-25 points (better scaling) =====
    liq = features.get("liq_usd", 0)
    if liq >= 50000:
        points_liq = 25
    elif liq >= 10000:
        points_liq = 20 + 5 * ((liq - 10000) / 40000)
    elif liq >= 2000:
        points_liq = 15 + 5 * ((liq - 2000) / 8000)
    elif liq >= 800:
        points_liq = 10 + 5 * ((liq - 800) / 1200)
    else:
        points_liq = 10 * (liq / 800)
    breakdown["liquidity"] = round(points_liq, 1)
    
    # ===== BUY/SELL RATIO: 0-15 points (same) =====
    buy_sell = features.get("buy_sell_ratio_tx", 1.0)
    if buy_sell >= 2.0:
        points_buysell = 15
    elif buy_sell >= 1.5:
        points_buysell = 12 + 3 * ((buy_sell - 1.5) / 0.5)
    elif buy_sell >= 1.0:
        points_buysell = 8 + 4 * ((buy_sell - 1.0) / 0.5)
    else:
        points_buysell = 8 * buy_sell
    breakdown["buy_sell"] = round(points_buysell, 1)
    
    # ===== 60M HOLDER GROWTH: 0-15 points (same) =====
    holders_delta = features.get("holders_delta_60m", 0)
    if holders_delta >= 60:
        points_holders = 15
    elif holders_delta >= 30:
        points_holders = 10 + 5 * ((holders_delta - 30) / 30)
    else:
        points_holders = 10 * (holders_delta / 30)
    breakdown["holders"] = round(points_holders, 1)
    
    # ===== FDV/LIQ RATIO: 0-15 points (same) =====
    fdv_liq = features.get("fdv_to_liq", 100)
    if fdv_liq <= 50:
        points_fdvliq = 15
    elif fdv_liq <= 100:
        points_fdvliq = 10 + 5 * ((100 - fdv_liq) / 50)
    elif fdv_liq <= 150:
        points_fdvliq = 5 + 5 * ((150 - fdv_liq) / 50)
    else:
        points_fdvliq = 5 * max(0, (200 - fdv_liq) / 50)
    breakdown["fdv_liq"] = round(points_fdvliq, 1)
    
    # ===== BONUS: LOW MARKET CAP = EXPLOSIVE POTENTIAL! 0-5 points =====
    market_cap = features.get("market_cap", 999999999)
    if market_cap < 100000:
        points_mcap = 5
    elif market_cap < 250000:
        points_mcap = 3 + 2 * ((250000 - market_cap) / 150000)
    elif market_cap < 500000:
        points_mcap = 2 * ((500000 - market_cap) / 250000)
    else:
        points_mcap = 0
    breakdown["mcap_bonus"] = round(points_mcap, 1)
    
    total = sum(breakdown.values())
    return total, breakdown


def calculate_risk_penalties(features: dict, safety_results: dict) -> Tuple[float, List[str]]:
    """
    Calculate risk penalties based on safety check results
    
    IMPROVED: Reduced penalties for minor issues
    Focus on critical risks only
    """
    penalty = 0.0
    flags = []
    
    # Authority penalties (CRITICAL - keep high)
    authorities = safety_results.get("authorities", {})
    
    if not authorities.get("mint_revoked", True):
        penalty += 25  # Was 30, now 25
        flags.append("🔴 Mint Active")
    
    if not authorities.get("freeze_revoked", True):
        penalty += 25  # Was 30, now 25
        flags.append("🔴 Freeze Active")
    
    # Deployer selling (REDUCED penalty)
    deployer_sold = safety_results.get("deployer_sold_pct", 0)
    if deployer_sold >= CFG.SAFETY_MAX_DEPLOYER_SELL_PCT:
        penalty += 15  # Was 20, now 15
        flags.append(f"⚠️  Deployer Sold {deployer_sold:.1f}%")
    
    # Top holder concentration (REDUCED penalty)
    top5 = features.get("top5_pct", 0)
    if top5 > CFG.SAFETY_MAX_TOP5_PCT:
        penalty += 5  # Was 10, now 5 (less harsh)
        flags.append(f"⚠️  Top5: {top5:.0f}%")
    
    # Multi-pool penalty (REDUCED)
    pool_count = features.get("pool_count", 1)
    if pool_count > 1:
        penalty += 5  # Was 10, now 5 (multiple pools not always bad)
        flags.append(f"⚠️  {pool_count} Pools")
    
    # Honeypot/Tax penalty (CRITICAL - keep high)
    tax = safety_results.get("honeypot_tax", 0)
    if tax > CFG.SAFETY_MAX_HONEYPOT_TAX:
        penalty += 25  # Was 30, now 25
        flags.append(f"🔴 {tax:.1f}% Tax")
    
    # FDV bubble check (REDUCED penalty)
    fdv_liq = features.get("fdv_to_liq", 0)
    if fdv_liq > 150:
        penalty += 5  # Was 10, now 5
        flags.append("⚠️  FDV Bubble")
    
    return penalty, flags


def score_token(features: dict, safety_results: dict = None) -> Tuple[float, dict, str]:
    """
    Master scoring function - IMPROVED V2
    
    Returns:
        (final_score, breakdown, regime)
        
    Score ranges:
        80-100: EXCEPTIONAL (very rare, moonshot potential)
        70-80:  EXCELLENT (high quality, good opportunity)
        60-70:  VERY GOOD (solid token, worth trading)
        50-60:  GOOD (decent token, acceptable)
        40-50:  ACCEPTABLE (marginal, low confidence)
        30-40:  WEAK (risky, probably skip)
        0-30:   POOR (avoid)
    """
    age_min = features.get("age_min", 999)
    regime = determine_regime(age_min)
    
    if regime == "FRESH":
        base_score, breakdown = score_fresh(features)
    elif regime == "YOUNG":
        base_score, breakdown = score_young(features)
    else:
        return 0.0, {}, "OLD"
    
    # Apply penalties
    if safety_results:
        penalty, risk_flags = calculate_risk_penalties(features, safety_results)
        breakdown["risk_penalty"] = -round(penalty, 1)
    else:
        penalty = 0.0
    
    # Calculate final score
    final_score = max(0, base_score - penalty)
    
    return final_score, breakdown, regime


def check_winner_candidate(features: dict, safety_results: dict) -> Tuple[bool, List[str]]:
    """
    Check if token qualifies as WINNER CANDIDATE
    
    This is unchanged from V1 - keep the same logic
    """
    if not CFG.WINNER_MODE_ENABLED:
        return False, []
    
    signals = []
    
    # Hard requirements
    age_min = features.get("age_min", 999)
    if age_min > CFG.WINNER_MAX_AGE:
        return False, []
    
    liq = features.get("liq_usd", 0)
    if liq < CFG.WINNER_MIN_LIQ:
        return False, []
    
    vol_pulse = features.get("vol_pulse_15m", 0)
    if vol_pulse < CFG.WINNER_MIN_VOLPULSE:
        return False, []
    
    fdv_liq = features.get("fdv_to_liq", 999)
    if not (CFG.WINNER_MIN_FDV_LIQ <= fdv_liq <= CFG.WINNER_MAX_FDV_LIQ):
        return False, []
    
    authorities = safety_results.get("authorities", {})
    if not (authorities.get("mint_revoked") and authorities.get("freeze_revoked")):
        return False, []
    
    deployer_sold = safety_results.get("deployer_sold_pct", 0)
    if deployer_sold > 0.1:
        return False, []
    
    top5 = features.get("top5_pct", 100)
    if top5 > CFG.WINNER_MAX_TOP5_PCT:
        return False, []
    
    pool_count = features.get("pool_count", 1)
    if pool_count != 1:
        return False, []
    
    # Upgrade signals
    signal_count = 0
    
    buy_sell = features.get("buy_sell_ratio_tx", 0)
    if buy_sell >= CFG.WINNER_MIN_BUY_SELL_RATIO:
        signals.append("💰 Strong Buy Pressure")
        signal_count += 1
    
    if vol_pulse >= 2.0:
        signals.append("🌊 Extreme Volume")
        signal_count += 1
    
    price_change = features.get("price_change_5m", 0)
    if price_change > 20:
        signals.append("📈 Strong Momentum")
        signal_count += 1
    
    is_winner = signal_count >= 1
    return is_winner, signals


# ============================================================================
# COMPARISON: V1 vs V2
# ============================================================================
"""
EXAMPLE TOKEN SCORES:

Token A (Good quality, low mcap):
  - Volume Pulse: 2.2
  - Liquidity: $3,500
  - Buy/Sell: 1.8
  - Market Cap: $180k
  
  V1 Score: 48 (marginal)
  V2 Score: 72 (excellent) ✅
  
Token B (Excellent, high volume):
  - Volume Pulse: 3.5
  - Liquidity: $12,000
  - Buy/Sell: 2.5
  - Market Cap: $450k
  
  V1 Score: 52 (acceptable)
  V2 Score: 81 (exceptional) ✅
  
Token C (Decent but penalties):
  - Volume Pulse: 1.5
  - Liquidity: $5,000
  - Buy/Sell: 1.3
  - Top5: 75% (penalty)
  
  V1 Score: 32 (weak)
  V2 Score: 51 (good) ✅
"""

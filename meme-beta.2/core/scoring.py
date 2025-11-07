# core/scoring.py
# ===============================================================================
# REGIME-AWARE SCORING SYSTEM with LOGISTIC CURVES
# NEW in Beta 2.0: Professional scoring that makes beta.1 look amateur
# ===============================================================================
from typing import Dict, Tuple, List
from core.utils import logistic, clamp01, safe_divide
from core import config as CFG

# ==================== REGIME DETERMINATION ====================

def determine_regime(age_minutes: float) -> str:
    """
    Determine which scoring regime applies based on token age.
    
    Args:
        age_minutes: Token age in minutes
        
    Returns:
        "FRESH", "YOUNG", or "OLD"
    """
    if age_minutes <= CFG.FRESH_MAX_AGE:
        return "FRESH"
    elif age_minutes <= CFG.YOUNG_MAX_AGE:
        return "YOUNG"
    else:
        return "OLD"


# ==================== FRESH REGIME SCORING ====================

def score_fresh(features: dict) -> Tuple[float, dict]:
    """
    FRESH regime scoring (0-12 minutes old).
    
    Formula weights:
    - 35% Volume Pulse (demand intensity - vol/liq in 15m)
    - 25% Liquidity (safety cushion)
    - 20% Buy/Sell Ratio (quality of buyers)
    - 10% FDV/Liq Ratio (valuation health)
    - 10% Holder Growth (distribution)
    
    Uses LOGISTIC CURVES to prevent over-rewarding outliers.
    This is WAY better than linear scoring in beta.1!
    
    Args:
        features: Token features dictionary
        
    Returns:
        (total_score, breakdown_dict)
    """
    breakdown = {}
    
    # === VOLUME PULSE: 0-35 points ===
    # Ideal: 1.0-2.5x liquidity in 15min
    # Using linear scaling up to 2.5x, then saturates
    vol_pulse = features.get("vol_pulse_15m", 0)
    points_volpulse = 35 * clamp01(vol_pulse / 2.5)
    breakdown["vol_pulse"] = round(points_volpulse, 1)
    
    # === LIQUIDITY: 0-25 points ===
    # Uses LOGISTIC curve to saturate above $100k
    # This prevents ultra-high liq from dominating score
    liq = features.get("liq_usd", 0)
    points_liq = 25 * logistic(liq, mid=25000, k=0.00015)
    breakdown["liquidity"] = round(points_liq, 1)
    
    # === BUY/SELL RATIO: 0-20 points ===
    # Ideal: 1.5-2.0x more buys than sells
    # Capped at 3.0 to prevent outliers
    buy_sell = features.get("buy_sell_ratio_tx", 1.0)
    points_buysell = 20 * clamp01(buy_sell / 2.0)
    breakdown["buy_sell"] = round(points_buysell, 1)
    
    # === FDV/LIQ RATIO: 0-10 points ===
    # Lower is better (less bubble risk)
    # Using INVERSE logistic: rewards low FDV/Liq
    fdv_liq = features.get("fdv_to_liq", 100)
    # Transform: higher FDV/Liq = lower score
    points_fdvliq = 10 * logistic(200 - fdv_liq, mid=80, k=0.05)
    breakdown["fdv_liq"] = round(points_fdvliq, 1)
    
    # === HOLDER GROWTH: 0-10 points ===
    # More new holders = better distribution
    # 20+ new holders in 15m = max points
    holders_delta = features.get("holders_delta_15m", 0)
    points_holders = 10 * clamp01(holders_delta / 20)
    breakdown["holders"] = round(points_holders, 1)
    
    # Calculate total
    total = sum(breakdown.values())
    
    return total, breakdown


# ==================== YOUNG REGIME SCORING ====================

def score_young(features: dict) -> Tuple[float, dict]:
    """
    YOUNG regime scoring (12-30 minutes old).
    
    Formula weights:
    - 30% Vol/Liq 24h (sustained demand)
    - 25% Liquidity (safety)
    - 15% Buy/Sell Ratio (quality)
    - 15% Holder Growth 60m (distribution trend)
    - 15% FDV/Liq Ratio (valuation)
    
    Shifts focus from early pulse to SUSTAINED metrics.
    
    Args:
        features: Token features dictionary
        
    Returns:
        (total_score, breakdown_dict)
    """
    breakdown = {}
    
    # === 24H VOLUME/LIQUIDITY: 0-30 points ===
    # Ideal: 3x+ liquidity in 24h shows sustained demand
    vol_to_liq = features.get("vol_to_liq_24h", 0)
    points_vol = 30 * clamp01(vol_to_liq / 3.0)
    breakdown["vol_24h"] = round(points_vol, 1)
    
    # === LIQUIDITY: 0-25 points ===
    # Same logistic curve as FRESH
    liq = features.get("liq_usd", 0)
    points_liq = 25 * logistic(liq, mid=25000, k=0.00015)
    breakdown["liquidity"] = round(points_liq, 1)
    
    # === BUY/SELL RATIO: 0-15 points ===
    buy_sell = features.get("buy_sell_ratio_tx", 1.0)
    points_buysell = 15 * clamp01(buy_sell / 2.0)
    breakdown["buy_sell"] = round(points_buysell, 1)
    
    # === 60M HOLDER GROWTH: 0-15 points ===
    # 50+ new holders in 60m = max points
    holders_delta = features.get("holders_delta_60m", 0)
    points_holders = 15 * clamp01(holders_delta / 50)
    breakdown["holders"] = round(points_holders, 1)
    
    # === FDV/LIQ RATIO: 0-15 points ===
    fdv_liq = features.get("fdv_to_liq", 100)
    points_fdvliq = 15 * logistic(200 - fdv_liq, mid=80, k=0.05)
    breakdown["fdv_liq"] = round(points_fdvliq, 1)
    
    # Calculate total
    total = sum(breakdown.values())
    
    return total, breakdown


# ==================== RISK PENALTIES ====================

def calculate_risk_penalties(features: dict, safety_results: dict) -> Tuple[float, List[str]]:
    """
    Calculate risk penalties based on safety check results.
    
    Penalties:
    - Mint/Freeze authority active: -30 each
    - Deployer selling: -20
    - High top holder concentration: -10
    - Multiple pools: -10
    - High honeypot tax: -30
    - FDV bubble (if detected): -10
    
    Args:
        features: Token features
        safety_results: Results from safety checks
        
    Returns:
        (total_penalty_points, list_of_risk_flags)
    """
    penalty = 0.0
    flags = []
    
    # === AUTHORITY PENALTIES ===
    authorities = safety_results.get("authorities", {})
    
    if not authorities.get("mint_revoked", True):
        penalty += 30
        flags.append("🔴 Mint Active")
    
    if not authorities.get("freeze_revoked", True):
        penalty += 30
        flags.append("🔴 Freeze Active")
    
    # === DEPLOYER SELLING ===
    deployer_sold = safety_results.get("deployer_sold_pct", 0)
    if deployer_sold >= CFG.SAFETY_MAX_DEPLOYER_SELL_PCT:
        penalty += 20
        flags.append(f"⚠️  Deployer Sold {deployer_sold:.1f}%")
    
    # === TOP HOLDER CONCENTRATION ===
    top5 = features.get("top5_pct", 0)
    if top5 > CFG.SAFETY_MAX_TOP5_PCT:
        penalty += 10
        flags.append(f"⚠️  Top5: {top5:.0f}%")
    
    # === MULTI-POOL PENALTY ===
    pool_count = features.get("pool_count", 1)
    if pool_count > 1:
        penalty += 10
        flags.append(f"⚠️  {pool_count} Pools")
    
    # === HONEYPOT/TAX PENALTY ===
    tax = safety_results.get("honeypot_tax", 0)
    if tax > CFG.SAFETY_MAX_HONEYPOT_TAX:
        penalty += 30
        flags.append(f"🔴 {tax:.1f}% Tax")
    
    # === FDV BUBBLE CHECK ===
    # If FDV/Liq is very high, it's a bubble
    fdv_liq = features.get("fdv_to_liq", 0)
    if fdv_liq > 150:
        penalty += 10
        flags.append("⚠️  FDV Bubble")
    
    return penalty, flags


# ==================== MASTER SCORING FUNCTION ====================

def score_token(features: dict, safety_results: dict = None) -> Tuple[float, dict, str]:
    """
    Master scoring function that handles both regimes.
    
    Process:
    1. Determine regime based on age
    2. Calculate base score for regime
    3. Apply risk penalties
    4. Return final score with breakdown
    
    Args:
        features: Token features dictionary
        safety_results: Safety check results (optional)
        
    Returns:
        (final_score, breakdown_dict, regime_name)
    """
    # Determine regime
    age_min = features.get("age_min", 999)
    regime = determine_regime(age_min)
    
    # Calculate base score based on regime
    if regime == "FRESH":
        base_score, breakdown = score_fresh(features)
    elif regime == "YOUNG":
        base_score, breakdown = score_young(features)
    else:
        # OLD tokens get 0
        return 0.0, {}, "OLD"
    
    # Calculate risk penalties
    if safety_results:
        penalty, risk_flags = calculate_risk_penalties(features, safety_results)
        breakdown["risk_penalty"] = -round(penalty, 1)
    else:
        penalty = 0.0
        risk_flags = []
    
    # Final score
    final_score = max(0, base_score - penalty)
    
    return final_score, breakdown, regime


# ==================== WINNER CANDIDATE CHECK ====================

def check_winner_candidate(features: dict, safety_results: dict) -> Tuple[bool, List[str]]:
    """
    Check if token qualifies as "WINNER CANDIDATE" (10x-100x potential).
    
    Strict criteria for early gem detection:
    1. Age ≤ 20 minutes (very early)
    2. Liquidity ≥ $2k (thin allowed for early entry)
    3. VolPulse ≥ 1.5x liq (real demand)
    4. FDV/Liq between 10-80 (not bubble, not dead)
    5. Authorities revoked (safety)
    6. Deployer neutral (no sells)
    7. Top5 ≤ 45% (decent distribution)
    8. Single pool only (no siphoning)
    
    Plus upgrade signals:
    - Strong buy pressure (buy/sell ≥ 1.7)
    - High volume pulse
    
    Args:
        features: Token features
        safety_results: Safety check results
        
    Returns:
        (is_winner, list_of_winner_signals)
    """
    if not CFG.WINNER_MODE_ENABLED:
        return False, []
    
    signals = []
    
    # === HARD REQUIREMENTS ===
    
    # Age check
    age_min = features.get("age_min", 999)
    if age_min > CFG.WINNER_MAX_AGE:
        return False, []
    
    # Liquidity check (allow thin liquidity)
    liq = features.get("liq_usd", 0)
    if liq < CFG.WINNER_MIN_LIQ:
        return False, []
    
    # Volume pulse check (must show real buying)
    vol_pulse = features.get("vol_pulse_15m", 0)
    if vol_pulse < CFG.WINNER_MIN_VOLPULSE:
        return False, []
    
    # FDV/Liq sweet spot
    fdv_liq = features.get("fdv_to_liq", 999)
    if not (CFG.WINNER_MIN_FDV_LIQ <= fdv_liq <= CFG.WINNER_MAX_FDV_LIQ):
        return False, []
    
    # Authorities must be revoked
    authorities = safety_results.get("authorities", {})
    if not (authorities.get("mint_revoked") and authorities.get("freeze_revoked")):
        return False, []
    
    # Deployer must be neutral (minimal selling)
    deployer_sold = safety_results.get("deployer_sold_pct", 0)
    if deployer_sold > 0.1:
        return False, []
    
    # Top holder concentration check
    top5 = features.get("top5_pct", 100)
    if top5 > CFG.WINNER_MAX_TOP5_PCT:
        return False, []
    
    # Single pool requirement
    pool_count = features.get("pool_count", 1)
    if pool_count != 1:
        return False, []
    
    # === UPGRADE SIGNALS ===
    # These signals increase confidence in winner status
    
    signal_count = 0
    
    # Signal 1: Strong buy pressure
    buy_sell = features.get("buy_sell_ratio_tx", 0)
    if buy_sell >= CFG.WINNER_MIN_BUY_SELL_RATIO:
        signals.append("💰 Strong Buy Pressure")
        signal_count += 1
    
    # Signal 2: Very high volume pulse
    if vol_pulse >= 2.0:
        signals.append("🌊 Extreme Volume")
        signal_count += 1
    
    # Signal 3: Price momentum
    price_change = features.get("price_change_5m", 0)
    if price_change > 20:
        signals.append("📈 Strong Momentum")
        signal_count += 1
    
    # Signal 4: Liquidity growing (if we have data)
    # This would need historical data - placeholder for now
    # if liq_growing:
    #     signals.append("💧 Liquidity Growing")
    #     signal_count += 1
    
    # Need at least 1 signal to be winner candidate
    is_winner = signal_count >= 1
    
    return is_winner, signals

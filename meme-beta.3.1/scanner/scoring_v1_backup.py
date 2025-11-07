# scanner/scoring.py
# Regime-aware scoring system
from typing import Dict, Tuple, List
from .utils import logistic, clamp01, safe_divide
from . import config as CFG

def determine_regime(age_minutes: float) -> str:
    """Determine which scoring regime applies based on token age"""
    if age_minutes <= CFG.FRESH_MAX_AGE:
        return "FRESH"
    elif age_minutes <= CFG.YOUNG_MAX_AGE:
        return "YOUNG"
    else:
        return "OLD"


def score_fresh(features: dict) -> Tuple[float, dict]:
    """FRESH regime scoring (0-12 minutes old)"""
    breakdown = {}
    
    # Volume Pulse: 0-35 points
    vol_pulse = features.get("vol_pulse_15m", 0)
    points_volpulse = 35 * clamp01(vol_pulse / 2.5)
    breakdown["vol_pulse"] = round(points_volpulse, 1)
    
    # Liquidity: 0-25 points
    liq = features.get("liq_usd", 0)
    points_liq = 25 * logistic(liq, mid=25000, k=0.00015)
    breakdown["liquidity"] = round(points_liq, 1)
    
    # Buy/Sell Ratio: 0-20 points
    buy_sell = features.get("buy_sell_ratio_tx", 1.0)
    points_buysell = 20 * clamp01(buy_sell / 2.0)
    breakdown["buy_sell"] = round(points_buysell, 1)
    
    # FDV/Liq Ratio: 0-10 points
    fdv_liq = features.get("fdv_to_liq", 100)
    points_fdvliq = 10 * logistic(200 - fdv_liq, mid=80, k=0.05)
    breakdown["fdv_liq"] = round(points_fdvliq, 1)
    
    # Holder Growth: 0-10 points
    holders_delta = features.get("holders_delta_15m", 0)
    points_holders = 10 * clamp01(holders_delta / 20)
    breakdown["holders"] = round(points_holders, 1)
    
    total = sum(breakdown.values())
    return total, breakdown


def score_young(features: dict) -> Tuple[float, dict]:
    """YOUNG regime scoring (12-30 minutes old)"""
    breakdown = {}
    
    # 24H Volume/Liquidity: 0-30 points
    vol_to_liq = features.get("vol_to_liq_24h", 0)
    points_vol = 30 * clamp01(vol_to_liq / 3.0)
    breakdown["vol_24h"] = round(points_vol, 1)
    
    # Liquidity: 0-25 points
    liq = features.get("liq_usd", 0)
    points_liq = 25 * logistic(liq, mid=25000, k=0.00015)
    breakdown["liquidity"] = round(points_liq, 1)
    
    # Buy/Sell Ratio: 0-15 points
    buy_sell = features.get("buy_sell_ratio_tx", 1.0)
    points_buysell = 15 * clamp01(buy_sell / 2.0)
    breakdown["buy_sell"] = round(points_buysell, 1)
    
    # 60M Holder Growth: 0-15 points
    holders_delta = features.get("holders_delta_60m", 0)
    points_holders = 15 * clamp01(holders_delta / 50)
    breakdown["holders"] = round(points_holders, 1)
    
    # FDV/Liq Ratio: 0-15 points
    fdv_liq = features.get("fdv_to_liq", 100)
    points_fdvliq = 15 * logistic(200 - fdv_liq, mid=80, k=0.05)
    breakdown["fdv_liq"] = round(points_fdvliq, 1)
    
    total = sum(breakdown.values())
    return total, breakdown


def calculate_risk_penalties(features: dict, safety_results: dict) -> Tuple[float, List[str]]:
    """Calculate risk penalties based on safety check results"""
    penalty = 0.0
    flags = []
    
    # Authority penalties
    authorities = safety_results.get("authorities", {})
    
    if not authorities.get("mint_revoked", True):
        penalty += 30
        flags.append("🔴 Mint Active")
    
    if not authorities.get("freeze_revoked", True):
        penalty += 30
        flags.append("🔴 Freeze Active")
    
    # Deployer selling
    deployer_sold = safety_results.get("deployer_sold_pct", 0)
    if deployer_sold >= CFG.SAFETY_MAX_DEPLOYER_SELL_PCT:
        penalty += 20
        flags.append(f"⚠️  Deployer Sold {deployer_sold:.1f}%")
    
    # Top holder concentration
    top5 = features.get("top5_pct", 0)
    if top5 > CFG.SAFETY_MAX_TOP5_PCT:
        penalty += 10
        flags.append(f"⚠️  Top5: {top5:.0f}%")
    
    # Multi-pool penalty
    pool_count = features.get("pool_count", 1)
    if pool_count > 1:
        penalty += 10
        flags.append(f"⚠️  {pool_count} Pools")
    
    # Honeypot/Tax penalty
    tax = safety_results.get("honeypot_tax", 0)
    if tax > CFG.SAFETY_MAX_HONEYPOT_TAX:
        penalty += 30
        flags.append(f"🔴 {tax:.1f}% Tax")
    
    # FDV bubble check
    fdv_liq = features.get("fdv_to_liq", 0)
    if fdv_liq > 150:
        penalty += 10
        flags.append("⚠️  FDV Bubble")
    
    return penalty, flags


def score_token(features: dict, safety_results: dict = None) -> Tuple[float, dict, str]:
    """Master scoring function"""
    age_min = features.get("age_min", 999)
    regime = determine_regime(age_min)
    
    if regime == "FRESH":
        base_score, breakdown = score_fresh(features)
    elif regime == "YOUNG":
        base_score, breakdown = score_young(features)
    else:
        return 0.0, {}, "OLD"
    
    if safety_results:
        penalty, risk_flags = calculate_risk_penalties(features, safety_results)
        breakdown["risk_penalty"] = -round(penalty, 1)
    else:
        penalty = 0.0
    
    final_score = max(0, base_score - penalty)
    return final_score, breakdown, regime


def check_winner_candidate(features: dict, safety_results: dict) -> Tuple[bool, List[str]]:
    """Check if token qualifies as WINNER CANDIDATE"""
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

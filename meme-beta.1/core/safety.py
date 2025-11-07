# core/safety.py
# Safety gates and rug detection
from typing import Dict, List, Tuple
from .config import (
    SKIP_MINT_AUTHORITY,
    SKIP_FREEZE_AUTHORITY,
    MAX_TOP5_CONCENTRATION,
    MAX_DEPLOYER_SELL_PCT,
    FDV_LIQ_MAX
)

def check_authorities(features: Dict) -> Tuple[bool, List[str]]:
    """
    Check mint and freeze authorities.
    These are critical rug vectors.
    
    Returns:
        (should_reject, list_of_flags)
    """
    flags = []
    reject = False
    
    # Note: DexScreener doesn't provide this
    # Would need Helius DAS API or on-chain parsing
    # Placeholder for now
    
    mint_authority_active = features.get("mint_authority_active", False)
    freeze_authority_active = features.get("freeze_authority_active", False)
    
    if mint_authority_active:
        flags.append("MINT_AUTH_ACTIVE")
        if SKIP_MINT_AUTHORITY:
            reject = True
    
    if freeze_authority_active:
        flags.append("FREEZE_AUTH_ACTIVE")
        if SKIP_FREEZE_AUTHORITY:
            reject = True
    
    return reject, flags

def check_lp_status(features: Dict) -> str:
    """
    Check LP lock/burn status.
    
    Returns:
        "LOCKED" | "BURNED" | "UNLOCKED" | "UNKNOWN"
    """
    # Note: Would need specific API for this
    # Placeholder
    lp_status = features.get("lp_status", "UNKNOWN")
    return lp_status

def check_top_holder_concentration(features: Dict) -> Tuple[bool, List[str]]:
    """
    Check if top 5 holders own too much (whale risk).
    
    Returns:
        (should_reject, list_of_flags)
    """
    flags = []
    reject = False
    
    # Note: Would need holder data from Helius DAS or similar
    # Placeholder
    top5_pct = features.get("top5_concentration_pct", 0)
    
    if top5_pct > MAX_TOP5_CONCENTRATION:
        flags.append(f"TOP5_CONC_{int(top5_pct)}%")
        reject = True
    
    return reject, flags

def check_deployer_behavior(features: Dict) -> Tuple[bool, List[str]]:
    """
    Check if deployer is selling early (major red flag).
    
    Returns:
        (should_reject, list_of_flags)
    """
    flags = []
    reject = False
    
    # Note: Would need deployer tracking
    # Placeholder
    deployer_sell_pct = features.get("deployer_sell_pct_30m", 0)
    deployer_net_sell = features.get("deployer_net_sell", False)
    
    if deployer_sell_pct > MAX_DEPLOYER_SELL_PCT:
        flags.append(f"DEPLOYER_SOLD_{deployer_sell_pct:.1f}%")
        reject = True
    
    if deployer_net_sell:
        flags.append("DEPLOYER_NET_SELL")
    
    return reject, flags

def check_fdv_liq_sanity(features: Dict) -> Tuple[bool, List[str]]:
    """
    Check FDV/Liq ratio for extreme values.
    
    Returns:
        (should_reject, list_of_flags)
    """
    flags = []
    reject = False
    
    mc = features.get("mcap_usd", 0)
    liq = features.get("liq_usd", 1)
    
    if mc > 0 and liq > 0:
        ratio = mc / liq
        if ratio > FDV_LIQ_MAX:
            flags.append(f"FDV_LIQ_{int(ratio)}X")
            reject = True
    
    return reject, flags

def check_liquidity_minimum(features: Dict, min_liq: float) -> Tuple[bool, List[str]]:
    """
    Check minimum liquidity threshold.
    
    Returns:
        (should_reject, list_of_flags)
    """
    flags = []
    reject = False
    
    liq = features.get("liq_usd", 0)
    
    if liq < min_liq:
        flags.append(f"LOW_LIQ_${int(liq)}")
        reject = True
    
    return reject, flags

def run_all_safety_checks(features: Dict, min_liq: float) -> Tuple[bool, List[str]]:
    """
    Run all safety checks.
    
    Returns:
        (should_reject, combined_list_of_flags)
    """
    all_flags = []
    should_reject = False
    
    # Check authorities
    reject, flags = check_authorities(features)
    all_flags.extend(flags)
    should_reject = should_reject or reject
    
    # Check top holder concentration
    reject, flags = check_top_holder_concentration(features)
    all_flags.extend(flags)
    should_reject = should_reject or reject
    
    # Check deployer behavior
    reject, flags = check_deployer_behavior(features)
    all_flags.extend(flags)
    should_reject = should_reject or reject
    
    # Check FDV/Liq sanity
    reject, flags = check_fdv_liq_sanity(features)
    all_flags.extend(flags)
    should_reject = should_reject or reject
    
    # Check minimum liquidity
    reject, flags = check_liquidity_minimum(features, min_liq)
    all_flags.extend(flags)
    should_reject = should_reject or reject
    
    # Add LP status as info (not rejection)
    lp_status = check_lp_status(features)
    if lp_status != "UNKNOWN":
        all_flags.append(f"LP_{lp_status}")
    
    return should_reject, all_flags

def calculate_risk_score(flags: List[str]) -> int:
    """
    Calculate overall risk score from flags.
    0 = safest, 100 = most risky
    """
    risk_weights = {
        "MINT_AUTH_ACTIVE": 40,
        "FREEZE_AUTH_ACTIVE": 40,
        "DEPLOYER_NET_SELL": 30,
        "TOP5_CONC": 20,
        "FDV_LIQ": 15,
        "LP_UNLOCKED": 25,
        "LOW_LIQ": 10,
    }
    
    total_risk = 0
    for flag in flags:
        for key, weight in risk_weights.items():
            if key in flag:
                total_risk += weight
                break
    
    return min(total_risk, 100)

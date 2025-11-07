# safety/risk_score.py
"""
RISK SCORING SYSTEM - Grades tokens from LOW to CRITICAL risk

This system replaces binary pass/fail with graduated risk levels.
Instead of rejecting risky tokens, we trade them with SMALLER positions!

Risk Levels:
- LOW: Safe token, use full position size (20% of bankroll)
- MEDIUM: Some warnings, use 40% position (8% of bankroll)
- HIGH: Multiple warnings, use 20% position (4% of bankroll)
- CRITICAL: Too dangerous, SKIP this token

This allows us to trade more opportunities while managing risk!
"""

from typing import Dict, List, Tuple, Any
import numpy as np


def calculate_risk_score(token: Dict) -> Tuple[str, int, List[str], Dict]:
    """
    Calculate comprehensive risk score for token
    
    Checks:
    1. Liquidity (is there enough to trade?)
    2. LP/MC ratio (is liquidity proportional to market cap?)
    3. Holder concentration (do few wallets control everything?)
    4. Authorities (can dev mint more tokens or freeze wallets?)
    5. Deployer history (has this dev rugged before?)
    6. Contract code (any honeypot/scam patterns?)
    
    Args:
        token: Dictionary with token info
    
    Returns:
        Tuple of:
        - risk_level: "LOW" / "MEDIUM" / "HIGH" / "CRITICAL"
        - warning_count: Number of warnings found
        - warnings: List of warning messages
        - details: Additional risk metrics
    """
    warnings = []
    warning_severity = []  # Track severity of each warning
    
    # === CHECK 1: LIQUIDITY ===
    liq = token.get('liquidity_usd', 0)
    
    if liq < 1000:
        warnings.append("CRITICAL: Very low liquidity (<$1k)")
        warning_severity.append(3)  # Critical warning
    elif liq < 5000:
        warnings.append("HIGH: Low liquidity (<$5k)")
        warning_severity.append(2)  # High warning
    elif liq < 10000:
        warnings.append("MEDIUM: Medium liquidity ($5-10k)")
        warning_severity.append(1)  # Medium warning
    
    # === CHECK 2: LP/MC RATIO ===
    mc = token.get('market_cap_usd', 1)
    lp_ratio = (liq / mc * 100) if mc > 0 else 0
    
    if lp_ratio < 5:
        warnings.append("HIGH: Very low LP/MC ratio (<5%)")
        warning_severity.append(2)
    elif lp_ratio < 10:
        warnings.append("MEDIUM: Low LP/MC ratio (<10%)")
        warning_severity.append(1)
    elif lp_ratio > 80:
        warnings.append("MEDIUM: Very high LP/MC ratio (>80%) - might be manipulated")
        warning_severity.append(1)
    
    # === CHECK 3: HOLDER CONCENTRATION ===
    top_1_pct = token.get('top_1_holder_pct', 0)
    top_5_pct = token.get('top_5_holders_pct', 0)
    top_10_pct = token.get('top_10_holders_pct', 0)
    
    if top_1_pct > 20:
        warnings.append("CRITICAL: Single wallet owns >20%")
        warning_severity.append(3)
    elif top_1_pct > 10:
        warnings.append("HIGH: Single wallet owns >10%")
        warning_severity.append(2)
    
    if top_5_pct > 70:
        warnings.append("HIGH: Top 5 wallets own >70%")
        warning_severity.append(2)
    elif top_5_pct > 50:
        warnings.append("MEDIUM: Top 5 wallets own >50%")
        warning_severity.append(1)
    
    # === CHECK 4: AUTHORITIES (Can dev rug?) ===
    mint_revoked = token.get('mint_authority_revoked', False)
    freeze_revoked = token.get('freeze_authority_revoked', False)
    
    if not mint_revoked:
        warnings.append("HIGH: Mint authority NOT revoked (dev can print tokens)")
        warning_severity.append(2)
    
    if not freeze_revoked:
        warnings.append("MEDIUM: Freeze authority active (dev can freeze wallets)")
        warning_severity.append(1)
    
    # === CHECK 5: DEPLOYER HISTORY ===
    deployer_rug_count = token.get('deployer_previous_rugs', 0)
    deployer_success_rate = token.get('deployer_success_rate', 100)
    
    if deployer_rug_count > 3:
        warnings.append("CRITICAL: Deployer has rugged >3 times before")
        warning_severity.append(3)
    elif deployer_rug_count > 0:
        warnings.append(f"HIGH: Deployer has rugged {deployer_rug_count} time(s) before")
        warning_severity.append(2)
    
    if deployer_success_rate < 20:
        warnings.append("HIGH: Deployer success rate <20%")
        warning_severity.append(2)
    elif deployer_success_rate < 50:
        warnings.append("MEDIUM: Deployer success rate <50%")
        warning_severity.append(1)
    
    # === CHECK 6: CONTRACT CODE ===
    has_honeypot_pattern = token.get('is_honeypot', False)
    has_hidden_mint = token.get('has_hidden_mint', False)
    has_blacklist = token.get('has_blacklist', False)
    
    if has_honeypot_pattern:
        warnings.append("CRITICAL: Honeypot pattern detected")
        warning_severity.append(3)
    
    if has_hidden_mint:
        warnings.append("CRITICAL: Hidden mint function detected")
        warning_severity.append(3)
    
    if has_blacklist:
        warnings.append("HIGH: Blacklist function detected")
        warning_severity.append(2)
    
    # === CHECK 7: TRADING TAXES ===
    buy_tax = token.get('buy_tax_pct', 0)
    sell_tax = token.get('sell_tax_pct', 0)
    
    if sell_tax > 10 or buy_tax > 10:
        warnings.append(f"HIGH: Tax >10% (buy: {buy_tax}%, sell: {sell_tax}%)")
        warning_severity.append(2)
    elif sell_tax > 5 or buy_tax > 5:
        warnings.append(f"MEDIUM: Tax >5% (buy: {buy_tax}%, sell: {sell_tax}%)")
        warning_severity.append(1)
    
    # === CHECK 8: HOLDER COUNT ===
    holder_count = token.get('holder_count', 0)
    
    if holder_count < 50:
        warnings.append("MEDIUM: Very few holders (<50)")
        warning_severity.append(1)
    
    # === CHECK 9: AGE ===
    age_minutes = token.get('age_minutes', 999)
    
    if age_minutes < 5:
        warnings.append("HIGH: Very new token (<5 minutes old)")
        warning_severity.append(2)
    
    # === CALCULATE RISK LEVEL ===
    warning_count = len(warnings)
    
    # Weight warnings by severity
    total_severity = sum(warning_severity) if warning_severity else 0
    
    # Determine risk level based on both count and severity
    if total_severity >= 8 or warning_count >= 6:
        risk_level = "CRITICAL"  # TOO RISKY - SKIP
    elif total_severity >= 5 or warning_count >= 4:
        risk_level = "HIGH"  # Very risky - tiny position
    elif total_severity >= 2 or warning_count >= 2:
        risk_level = "MEDIUM"  # Some risk - smaller position
    else:
        risk_level = "LOW"  # Safe - full position
    
    # === ADDITIONAL METRICS ===
    details = {
        'liquidity_score': _score_liquidity(liq),
        'lp_mc_ratio': round(lp_ratio, 2),
        'concentration_score': _score_concentration(top_1_pct, top_5_pct),
        'authority_score': _score_authorities(mint_revoked, freeze_revoked),
        'deployer_score': _score_deployer(deployer_rug_count, deployer_success_rate),
        'overall_safety_score': _calculate_overall_score(risk_level)
    }
    
    return risk_level, warning_count, warnings, details


def _score_liquidity(liq: float) -> float:
    """
    Score liquidity from 0-10
    - 10 = Excellent (>$50k)
    - 5 = OK ($5-10k)
    - 0 = Terrible (<$1k)
    """
    if liq >= 50000:
        return 10.0
    elif liq >= 25000:
        return 8.0
    elif liq >= 10000:
        return 6.0
    elif liq >= 5000:
        return 4.0
    elif liq >= 1000:
        return 2.0
    else:
        return 0.0


def _score_concentration(top_1: float, top_5: float) -> float:
    """
    Score holder concentration from 0-10
    - 10 = Very distributed (democratic)
    - 0 = Highly concentrated (few control everything)
    """
    score = 10.0
    
    # Penalize high concentration
    if top_1 > 20:
        score -= 5.0
    elif top_1 > 10:
        score -= 3.0
    elif top_1 > 5:
        score -= 1.0
    
    if top_5 > 70:
        score -= 3.0
    elif top_5 > 50:
        score -= 2.0
    elif top_5 > 35:
        score -= 1.0
    
    return max(0.0, score)


def _score_authorities(mint_revoked: bool, freeze_revoked: bool) -> float:
    """
    Score based on token authorities from 0-10
    - 10 = All authorities revoked (safe)
    - 0 = All authorities active (dev can rug anytime)
    """
    score = 10.0
    
    if not mint_revoked:
        score -= 5.0  # Mint is the most dangerous
    
    if not freeze_revoked:
        score -= 3.0  # Freeze is bad but not as bad as mint
    
    return max(0.0, score)


def _score_deployer(rug_count: int, success_rate: float) -> float:
    """
    Score deployer history from 0-10
    - 10 = Clean history
    - 0 = Serial rugger
    """
    score = 10.0
    
    # Penalize rugs
    score -= rug_count * 2.0
    
    # Penalize low success rate
    if success_rate < 20:
        score -= 4.0
    elif success_rate < 50:
        score -= 2.0
    
    return max(0.0, score)


def _calculate_overall_score(risk_level: str) -> float:
    """Convert risk level to 0-10 score"""
    mapping = {
        'LOW': 8.5,
        'MEDIUM': 6.0,
        'HIGH': 3.5,
        'CRITICAL': 1.0
    }
    return mapping.get(risk_level, 5.0)


def get_position_size_multiplier(risk_level: str) -> float:
    """
    Get position size multiplier based on risk
    
    Example:
    - Want to trade $50 (20% of $250 bankroll)
    - If LOW risk: $50 × 1.0 = $50 (full size)
    - If MEDIUM risk: $50 × 0.4 = $20 (40% size)
    - If HIGH risk: $50 × 0.2 = $10 (20% size)
    - If CRITICAL: Don't trade!
    
    Returns:
        Multiplier: 1.0 (full) / 0.4 (medium) / 0.2 (small) / 0.0 (skip)
    """
    multipliers = {
        'LOW': 1.0,      # Full position
        'MEDIUM': 0.4,   # 40% of normal
        'HIGH': 0.2,     # 20% of normal
        'CRITICAL': 0.0  # Skip completely
    }
    return multipliers.get(risk_level, 0.5)


def get_adjusted_stop_loss(risk_level: str, base_stop: float = 12.0) -> float:
    """
    Adjust stop loss based on risk
    
    Riskier tokens = tighter stops (exit faster if losing)
    
    Args:
        risk_level: Risk level of token
        base_stop: Base stop loss percentage (default -12%)
    
    Returns:
        Adjusted stop loss percentage
    """
    adjustments = {
        'LOW': 1.0,      # Normal stop (-12%)
        'MEDIUM': 0.75,  # Tighter stop (-9%)
        'HIGH': 0.5,     # Much tighter stop (-6%)
        'CRITICAL': 0.0  # Don't trade
    }
    multiplier = adjustments.get(risk_level, 1.0)
    return base_stop * multiplier


# Example usage for REPLACE ME:
"""
# When evaluating a token before entry:

risk_level, warning_count, warnings, details = calculate_risk_score(token)

print(f"Risk Level: {risk_level}")
print(f"Warnings: {warning_count}")
for w in warnings:
    print(f"  - {w}")

# Decide if we should trade
if risk_level == "CRITICAL":
    print("❌ TOO RISKY - SKIP this token")
else:
    # Calculate position size
    base_position = 50.0  # Want to trade $50
    multiplier = get_position_size_multiplier(risk_level)
    actual_position = base_position * multiplier
    
    print(f"✅ Trading with ${actual_position:.2f} ({risk_level} risk)")
    
    # Adjust stop loss
    stop_loss = get_adjusted_stop_loss(risk_level)
    print(f"Stop loss: -{stop_loss:.1f}%")

# Use in ML features:
features['risk_level_low'] = 1.0 if risk_level == 'LOW' else 0.0
features['risk_level_medium'] = 1.0 if risk_level == 'MEDIUM' else 0.0
features['risk_level_high'] = 1.0 if risk_level == 'HIGH' else 0.0
features['risk_warning_count'] = warning_count
features['overall_safety_score'] = details['overall_safety_score']
"""

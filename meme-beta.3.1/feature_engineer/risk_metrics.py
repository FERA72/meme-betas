"""
RISK METRICS MODULE

This module computes risk-related features that help identify dangerous situations:
- Rug pull indicators
- Liquidity drain detection
- Holder concentration risk
- Deployer activity risk
- Honeypot indicators

These metrics are CRITICAL for safe trading!
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta


# ============================================
# RUG PULL DETECTION
# ============================================

def detect_liquidity_drain(
    liquidity_series: pd.Series,
    threshold_pct: float = 0.30,
    timeframe_minutes: int = 15
) -> Dict[str, Any]:
    """
    Detect sudden liquidity drains (potential rug pull).
    
    A rug pull often involves the deployer removing liquidity suddenly.
    
    Args:
        liquidity_series: Time series of liquidity values
        threshold_pct: % drop that triggers alert (e.g., 0.30 = 30%)
        timeframe_minutes: Time window to check
        
    Returns:
        Dictionary with drain detection results
    """
    result = {
        'is_draining': False,
        'drain_rate': 0.0,
        'max_drop_pct': 0.0,
        'alert_level': 'SAFE'  # SAFE, WARNING, CRITICAL
    }
    
    if len(liquidity_series) < 2:
        return result
    
    # Get recent liquidity
    recent_liq = liquidity_series.tail(timeframe_minutes)
    
    if len(recent_liq) < 2:
        return result
    
    # Calculate max drop from peak
    peak_liq = recent_liq.max()
    current_liq = recent_liq.iloc[-1]
    
    if peak_liq > 0:
        drop_pct = (peak_liq - current_liq) / peak_liq
        result['max_drop_pct'] = float(drop_pct)
        
        # Check if drop exceeds threshold
        if drop_pct >= threshold_pct:
            result['is_draining'] = True
            
            # Calculate drain rate (% per minute)
            time_diff = len(recent_liq)
            if time_diff > 0:
                result['drain_rate'] = float(drop_pct / time_diff)
            
            # Set alert level
            if drop_pct >= 0.50:
                result['alert_level'] = 'CRITICAL'
            elif drop_pct >= 0.30:
                result['alert_level'] = 'WARNING'
    
    return result


def detect_deployer_sell(
    deployer_balance_series: pd.Series,
    threshold_pct: float = 0.20
) -> Dict[str, Any]:
    """
    Detect if deployer is selling large amounts.
    
    If the deployer starts dumping tokens, that's a red flag.
    
    Args:
        deployer_balance_series: Deployer's token balance over time
        threshold_pct: % sell that triggers alert
        
    Returns:
        Dictionary with deployer activity
    """
    result = {
        'is_selling': False,
        'sell_amount_pct': 0.0,
        'alert_level': 'SAFE'
    }
    
    if len(deployer_balance_series) < 2:
        return result
    
    # Get initial and current balance
    initial_balance = deployer_balance_series.iloc[0]
    current_balance = deployer_balance_series.iloc[-1]
    
    if initial_balance > 0:
        # Calculate how much was sold
        sold_pct = (initial_balance - current_balance) / initial_balance
        result['sell_amount_pct'] = float(sold_pct)
        
        if sold_pct >= threshold_pct:
            result['is_selling'] = True
            
            if sold_pct >= 0.50:
                result['alert_level'] = 'CRITICAL'
            elif sold_pct >= 0.20:
                result['alert_level'] = 'WARNING'
    
    return result


def check_honeypot_indicators(
    num_successful_sells: int,
    num_failed_sells: int,
    buy_tax_pct: float = 0.0,
    sell_tax_pct: float = 0.0
) -> Dict[str, Any]:
    """
    Check for honeypot indicators.
    
    A honeypot is a scam where you can buy but can't sell (or sell with huge tax).
    
    Args:
        num_successful_sells: Number of successful sell transactions
        num_failed_sells: Number of failed sell transactions
        buy_tax_pct: Buy tax percentage
        sell_tax_pct: Sell tax percentage
        
    Returns:
        Dictionary with honeypot indicators
    """
    result = {
        'is_honeypot': False,
        'confidence': 0.0,
        'reasons': []
    }
    
    total_sells = num_successful_sells + num_failed_sells
    
    # Indicator 1: High percentage of failed sells
    if total_sells > 0:
        fail_rate = num_failed_sells / total_sells
        
        if fail_rate > 0.80:
            result['is_honeypot'] = True
            result['confidence'] += 0.6
            result['reasons'].append('High sell failure rate')
    
    # Indicator 2: Extremely high sell tax
    if sell_tax_pct > 0.10:  # 10% is suspicious
        result['is_honeypot'] = True
        result['confidence'] += 0.3
        result['reasons'].append(f'High sell tax: {sell_tax_pct*100:.1f}%')
    
    # Indicator 3: No successful sells at all
    if num_successful_sells == 0 and num_failed_sells > 5:
        result['is_honeypot'] = True
        result['confidence'] += 0.5
        result['reasons'].append('No successful sells detected')
    
    # Cap confidence at 1.0
    result['confidence'] = min(result['confidence'], 1.0)
    
    return result


# ============================================
# HOLDER CONCENTRATION RISK
# ============================================

def compute_holder_risk(
    holder_distribution: Dict[str, float],
    top_n: int = 10
) -> Dict[str, float]:
    """
    Compute holder concentration risk.
    
    If a few wallets hold most of the supply, they can dump and crash price.
    
    Args:
        holder_distribution: Dictionary of {wallet: percentage_of_supply}
        top_n: Number of top holders to consider
        
    Returns:
        Dictionary with risk metrics
    """
    if not holder_distribution:
        return {
            'top5_concentration': 0.0,
            'top10_concentration': 0.0,
            'gini_coefficient': 0.0,
            'risk_level': 'UNKNOWN'
        }
    
    # Sort holders by percentage (descending)
    sorted_holders = sorted(holder_distribution.items(), key=lambda x: x[1], reverse=True)
    
    # Calculate top N concentration
    top5_pct = sum([pct for _, pct in sorted_holders[:5]])
    top10_pct = sum([pct for _, pct in sorted_holders[:10]])
    
    # Calculate Gini coefficient (measure of inequality)
    # 0 = perfectly equal, 1 = one wallet has everything
    percentages = [pct for _, pct in sorted_holders]
    gini = calculate_gini(percentages)
    
    # Determine risk level
    if top5_pct > 0.70:  # Top 5 hold > 70%
        risk_level = 'HIGH'
    elif top5_pct > 0.50:  # Top 5 hold > 50%
        risk_level = 'MEDIUM'
    else:
        risk_level = 'LOW'
    
    return {
        'top5_concentration': float(top5_pct),
        'top10_concentration': float(top10_pct),
        'gini_coefficient': float(gini),
        'risk_level': risk_level
    }


def calculate_gini(values: List[float]) -> float:
    """
    Calculate Gini coefficient.
    
    0 = perfect equality
    1 = perfect inequality (one person has everything)
    
    Args:
        values: List of values (e.g., token holdings)
        
    Returns:
        Gini coefficient
    """
    if not values or len(values) == 0:
        return 0.0
    
    # Sort values
    sorted_values = sorted(values)
    n = len(sorted_values)
    
    # Calculate Gini
    cumsum = np.cumsum(sorted_values)
    gini = (2 * np.sum((np.arange(1, n+1) * sorted_values))) / (n * cumsum[-1]) - (n + 1) / n
    
    return gini


# ============================================
# LIQUIDITY STABILITY RISK
# ============================================

def assess_liquidity_stability(
    liquidity_series: pd.Series,
    volume_series: pd.Series
) -> Dict[str, Any]:
    """
    Assess how stable the liquidity is.
    
    Unstable liquidity = higher risk of rug or manipulation.
    
    Args:
        liquidity_series: Time series of liquidity
        volume_series: Time series of volume
        
    Returns:
        Dictionary with stability metrics
    """
    result = {
        'stability_score': 0.0,
        'volatility': 0.0,
        'volume_to_liq_ratio': 0.0,
        'risk_level': 'UNKNOWN'
    }
    
    if len(liquidity_series) < 2:
        return result
    
    # Calculate coefficient of variation (std / mean)
    std = liquidity_series.std()
    mean = liquidity_series.mean()
    
    if mean > 0:
        cv = std / mean
        
        # Stability score: 1 = very stable, 0 = very unstable
        stability = 1.0 / (1.0 + cv)
        result['stability_score'] = float(stability)
        result['volatility'] = float(cv)
        
        # Determine risk level
        if cv > 0.50:  # Very unstable
            result['risk_level'] = 'HIGH'
        elif cv > 0.20:
            result['risk_level'] = 'MEDIUM'
        else:
            result['risk_level'] = 'LOW'
    
    # Volume to liquidity ratio
    if len(volume_series) > 0:
        avg_volume = volume_series.mean()
        avg_liq = liquidity_series.mean()
        
        if avg_liq > 0:
            result['volume_to_liq_ratio'] = float(avg_volume / avg_liq)
    
    return result


# ============================================
# POOL MIGRATION DETECTION
# ============================================

def detect_pool_migration(
    liquidity_by_pool: Dict[str, pd.Series]
) -> Dict[str, Any]:
    """
    Detect if liquidity is being migrated to a new pool.
    
    Sometimes deployers drain one pool and move to another (scam).
    
    Args:
        liquidity_by_pool: Dictionary of {pool_address: liquidity_series}
        
    Returns:
        Dictionary with migration detection
    """
    result = {
        'is_migrating': False,
        'source_pool': None,
        'target_pool': None,
        'confidence': 0.0
    }
    
    if len(liquidity_by_pool) < 2:
        return result
    
    # Look for pools where liquidity is decreasing rapidly
    # and others where it's increasing rapidly
    
    declining_pools = []
    growing_pools = []
    
    for pool_addr, liq_series in liquidity_by_pool.items():
        if len(liq_series) < 2:
            continue
        
        # Calculate change rate
        first_liq = liq_series.iloc[0]
        last_liq = liq_series.iloc[-1]
        
        if first_liq > 0:
            change_pct = (last_liq - first_liq) / first_liq
            
            if change_pct < -0.30:  # Declining > 30%
                declining_pools.append((pool_addr, change_pct))
            elif change_pct > 0.30:  # Growing > 30%
                growing_pools.append((pool_addr, change_pct))
    
    # If we have declining AND growing pools, likely migration
    if declining_pools and growing_pools:
        result['is_migrating'] = True
        result['source_pool'] = declining_pools[0][0]
        result['target_pool'] = growing_pools[0][0]
        result['confidence'] = 0.8
    
    return result


# ============================================
# COMPREHENSIVE RISK ASSESSMENT
# ============================================

def assess_overall_risk(
    liquidity_series: pd.Series,
    volume_series: pd.Series = None,
    holder_distribution: Dict[str, float] = None,
    deployer_balance_series: pd.Series = None,
    num_successful_sells: int = 0,
    num_failed_sells: int = 0,
    sell_tax_pct: float = 0.0
) -> Dict[str, Any]:
    """
    Comprehensive risk assessment combining all indicators.
    
    This is the MAIN risk function that combines everything.
    
    Args:
        liquidity_series: Liquidity over time
        volume_series: Volume over time (optional)
        holder_distribution: Token holder distribution (optional)
        deployer_balance_series: Deployer's balance over time (optional)
        num_successful_sells: Number of successful sells
        num_failed_sells: Number of failed sells
        sell_tax_pct: Sell tax percentage
        
    Returns:
        Dictionary with overall risk assessment
    """
    risk_assessment = {
        'overall_risk_score': 0.0,
        'risk_level': 'UNKNOWN',
        'warnings': [],
        'critical_flags': []
    }
    
    risk_score = 0.0  # 0 = safe, 1 = very risky
    
    # 1. Check liquidity drain
    if liquidity_series is not None and len(liquidity_series) > 0:
        drain_result = detect_liquidity_drain(liquidity_series)
        
        if drain_result['is_draining']:
            risk_score += 0.4
            
            if drain_result['alert_level'] == 'CRITICAL':
                risk_assessment['critical_flags'].append('Severe liquidity drain detected')
            else:
                risk_assessment['warnings'].append('Liquidity draining')
    
    # 2. Check deployer activity
    if deployer_balance_series is not None and len(deployer_balance_series) > 0:
        deployer_result = detect_deployer_sell(deployer_balance_series)
        
        if deployer_result['is_selling']:
            risk_score += 0.3
            
            if deployer_result['alert_level'] == 'CRITICAL':
                risk_assessment['critical_flags'].append('Deployer dumping tokens')
            else:
                risk_assessment['warnings'].append('Deployer selling')
    
    # 3. Check honeypot indicators
    honeypot_result = check_honeypot_indicators(
        num_successful_sells, num_failed_sells, 0.0, sell_tax_pct
    )
    
    if honeypot_result['is_honeypot']:
        risk_score += 0.4
        risk_assessment['critical_flags'].append('Honeypot indicators detected')
    
    # 4. Check holder concentration
    if holder_distribution:
        holder_risk = compute_holder_risk(holder_distribution)
        
        if holder_risk['risk_level'] == 'HIGH':
            risk_score += 0.2
            risk_assessment['warnings'].append('High holder concentration')
    
    # 5. Check liquidity stability
    if liquidity_series is not None and volume_series is not None:
        stability_result = assess_liquidity_stability(liquidity_series, volume_series)
        
        if stability_result['risk_level'] == 'HIGH':
            risk_score += 0.15
            risk_assessment['warnings'].append('Unstable liquidity')
    
    # Cap risk score at 1.0
    risk_score = min(risk_score, 1.0)
    risk_assessment['overall_risk_score'] = float(risk_score)
    
    # Determine risk level
    if risk_score >= 0.70:
        risk_assessment['risk_level'] = 'CRITICAL'
    elif risk_score >= 0.40:
        risk_assessment['risk_level'] = 'HIGH'
    elif risk_score >= 0.20:
        risk_assessment['risk_level'] = 'MEDIUM'
    else:
        risk_assessment['risk_level'] = 'LOW'
    
    return risk_assessment


# ============================================
# EXAMPLE USAGE
# ============================================

if __name__ == "__main__":
    """
    Test risk metrics.
    
    To run: python feature_engineer/risk_metrics.py
    """
    
    print("Testing risk metrics...")
    
    # Scenario 1: Safe coin
    print("\n=== SCENARIO 1: Safe Coin ===")
    safe_liquidity = pd.Series([100000, 101000, 102000, 103000, 104000])
    safe_volume = pd.Series([5000, 5200, 5100, 5300, 5200])
    
    risk_result = assess_overall_risk(
        liquidity_series=safe_liquidity,
        volume_series=safe_volume,
        num_successful_sells=50,
        num_failed_sells=2
    )
    
    print(f"Risk Score: {risk_result['overall_risk_score']:.2f}")
    print(f"Risk Level: {risk_result['risk_level']}")
    print(f"Warnings: {risk_result['warnings']}")
    print(f"Critical Flags: {risk_result['critical_flags']}")
    
    # Scenario 2: Rug pull
    print("\n=== SCENARIO 2: Rug Pull ===")
    rug_liquidity = pd.Series([100000, 98000, 90000, 70000, 30000])
    rug_volume = pd.Series([5000, 5200, 5100, 5300, 5200])
    
    risk_result = assess_overall_risk(
        liquidity_series=rug_liquidity,
        volume_series=rug_volume,
        num_successful_sells=10,
        num_failed_sells=40
    )
    
    print(f"Risk Score: {risk_result['overall_risk_score']:.2f}")
    print(f"Risk Level: {risk_result['risk_level']}")
    print(f"Warnings: {risk_result['warnings']}")
    print(f"Critical Flags: {risk_result['critical_flags']}")
    
    print("\n✅ Risk metrics test complete!")

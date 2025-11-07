# feature_engineer/holder_topology.py
"""
HOLDER TOPOLOGY ANALYZER - Detects whale concentration and clusters

What is holder topology?
- Analyzes how tokens are distributed among holders
- Key metrics:
  1. Gini index: How unequal is distribution? (0 = equal, 1 = one person owns all)
  2. Clustering: Are holders connected? (whales might be same person with multiple wallets)
  3. Top holder %: Do a few wallets control everything?

Example:
- Good: 1000 holders, each owns 0.1% (Gini ~0.3)
- Bad: 5 whales own 80%, rest own 20% (Gini ~0.9) -> RUG RISK!

This helps us avoid tokens controlled by few wallets!
"""

import numpy as np
from typing import List, Dict, Optional, Any


def calculate_gini_index(holder_balances: List[float]) -> float:
    """
    Calculate Gini coefficient (inequality measure)
    
    Gini index:
    - 0.0 = Perfect equality (everyone has same amount)
    - 1.0 = Perfect inequality (one person has everything)
    
    Interpretation:
    - 0.0-0.3: Good distribution (democratic)
    - 0.3-0.5: Moderate concentration (OK)
    - 0.5-0.7: High concentration (risky)
    - 0.7-1.0: Extreme concentration (RUG WARNING!)
    
    Args:
        holder_balances: List of token amounts each holder has
    
    Returns:
        Gini coefficient (0-1)
    """
    if not holder_balances or len(holder_balances) < 2:
        return 0.0
    
    # Sort balances
    sorted_balances = np.sort(holder_balances)
    n = len(sorted_balances)
    
    # Calculate Gini using formula:
    # G = (2 * sum(i * x[i])) / (n * sum(x)) - (n + 1) / n
    
    cumsum = np.cumsum(sorted_balances)
    total = cumsum[-1]
    
    if total == 0:
        return 0.0
    
    # Weighted sum
    weighted_sum = sum((i + 1) * bal for i, bal in enumerate(sorted_balances))
    
    gini = (2 * weighted_sum) / (n * total) - (n + 1) / n
    
    return round(gini, 4)


def analyze_holder_distribution(holders: List[Dict]) -> Dict[str, Any]:
    """
    Comprehensive holder analysis
    
    Args:
        holders: List of holders, each with:
                - 'address': Wallet address
                - 'balance': Token amount
                - 'balance_pct': Percentage of supply
    
    Returns:
        Dictionary with metrics:
        - 'gini_index': Inequality measure (0-1)
        - 'top_1_pct': % owned by largest holder
        - 'top_5_pct': % owned by top 5 holders
        - 'top_10_pct': % owned by top 10 holders
        - 'top_20_pct': % owned by top 20 holders
        - 'holder_count': Total number of holders
        - 'concentration_risk': Risk level (LOW/MEDIUM/HIGH/CRITICAL)
    """
    if not holders:
        return {
            'gini_index': 0.0,
            'top_1_pct': 0.0,
            'top_5_pct': 0.0,
            'top_10_pct': 0.0,
            'top_20_pct': 0.0,
            'holder_count': 0,
            'concentration_risk': 'UNKNOWN'
        }
    
    # Extract balances
    balances = [h.get('balance', 0) for h in holders]
    
    # Calculate Gini
    gini = calculate_gini_index(balances)
    
    # Sort holders by balance (largest first)
    sorted_holders = sorted(holders, key=lambda h: h.get('balance', 0), reverse=True)
    
    # Calculate total supply
    total_supply = sum(balances)
    
    if total_supply == 0:
        return {
            'gini_index': 0.0,
            'top_1_pct': 0.0,
            'top_5_pct': 0.0,
            'top_10_pct': 0.0,
            'top_20_pct': 0.0,
            'holder_count': len(holders),
            'concentration_risk': 'UNKNOWN'
        }
    
    # Calculate top holder percentages
    top_1_pct = (sorted_holders[0].get('balance', 0) / total_supply * 100) if len(sorted_holders) >= 1 else 0
    
    top_5_balance = sum(h.get('balance', 0) for h in sorted_holders[:5])
    top_5_pct = (top_5_balance / total_supply * 100) if len(sorted_holders) >= 5 else top_1_pct
    
    top_10_balance = sum(h.get('balance', 0) for h in sorted_holders[:10])
    top_10_pct = (top_10_balance / total_supply * 100) if len(sorted_holders) >= 10 else top_5_pct
    
    top_20_balance = sum(h.get('balance', 0) for h in sorted_holders[:20])
    top_20_pct = (top_20_balance / total_supply * 100) if len(sorted_holders) >= 20 else top_10_pct
    
    # Determine concentration risk
    if top_5_pct > 70 or gini > 0.8:
        concentration_risk = 'CRITICAL'
    elif top_5_pct > 50 or gini > 0.6:
        concentration_risk = 'HIGH'
    elif top_5_pct > 35 or gini > 0.4:
        concentration_risk = 'MEDIUM'
    else:
        concentration_risk = 'LOW'
    
    return {
        'gini_index': round(gini, 4),
        'top_1_pct': round(top_1_pct, 2),
        'top_5_pct': round(top_5_pct, 2),
        'top_10_pct': round(top_10_pct, 2),
        'top_20_pct': round(top_20_pct, 2),
        'holder_count': len(holders),
        'concentration_risk': concentration_risk
    }


def detect_holder_clusters(holders: List[Dict], similarity_threshold: float = 0.8) -> Dict[str, Any]:
    """
    Detect if holders might be same person with multiple wallets
    
    Clustering signals:
    - Similar balance amounts (all hold ~same amount)
    - Similar transaction patterns
    - All bought at same time
    
    Args:
        holders: List of holders with balance and metadata
        similarity_threshold: How similar to be considered a cluster (0-1)
    
    Returns:
        Dictionary with:
        - 'cluster_count': Number of potential clusters detected
        - 'clustered_supply_pct': % of supply in clusters
        - 'is_suspicious': True if clustering suggests manipulation
    """
    if not holders or len(holders) < 10:
        return {
            'cluster_count': 0,
            'clustered_supply_pct': 0.0,
            'is_suspicious': False
        }
    
    # Extract balances
    balances = np.array([h.get('balance', 0) for h in holders])
    total_supply = balances.sum()
    
    # Find holders with similar balances (within 20% of each other)
    clusters = []
    used = set()
    
    for i, balance_i in enumerate(balances):
        if i in used or balance_i == 0:
            continue
        
        # Find all holders with similar balance
        cluster = [i]
        for j, balance_j in enumerate(balances):
            if j <= i or j in used or balance_j == 0:
                continue
            
            # Check if balances are similar (within 20%)
            ratio = min(balance_i, balance_j) / max(balance_i, balance_j)
            if ratio >= 0.8:  # Within 20% of each other
                cluster.append(j)
                used.add(j)
        
        if len(cluster) >= 3:  # Need at least 3 similar balances
            clusters.append(cluster)
            used.add(i)
    
    # Calculate clustered supply
    clustered_balance = sum(balances[i] for cluster in clusters for i in cluster)
    clustered_supply_pct = (clustered_balance / total_supply * 100) if total_supply > 0 else 0
    
    # Suspicious if:
    # 1. Multiple clusters detected
    # 2. Clusters control >30% of supply
    is_suspicious = (len(clusters) >= 2 and clustered_supply_pct > 30)
    
    return {
        'cluster_count': len(clusters),
        'clustered_supply_pct': round(clustered_supply_pct, 2),
        'is_suspicious': is_suspicious
    }


def calculate_holder_health_score(holders: List[Dict]) -> float:
    """
    Overall holder health score (0-10)
    
    Higher = healthier distribution (safer token)
    Lower = concentrated/suspicious (riskier token)
    
    Returns:
        Score 0-10:
        - 8-10: Excellent distribution (safe)
        - 6-8: Good distribution (OK)
        - 4-6: Moderate concentration (some risk)
        - 2-4: High concentration (risky)
        - 0-2: Extreme concentration (DANGER!)
    """
    if not holders or len(holders) < 10:
        return 5.0  # Neutral score if not enough data
    
    score = 10.0  # Start at perfect
    
    # Analyze distribution
    dist = analyze_holder_distribution(holders)
    
    # Penalize high Gini (inequality)
    gini = dist['gini_index']
    if gini > 0.8:
        score -= 5.0
    elif gini > 0.6:
        score -= 3.0
    elif gini > 0.4:
        score -= 1.5
    
    # Penalize high top holder concentration
    top_5 = dist['top_5_pct']
    if top_5 > 70:
        score -= 4.0
    elif top_5 > 50:
        score -= 2.5
    elif top_5 > 35:
        score -= 1.0
    
    # Penalize clustering
    clusters = detect_holder_clusters(holders)
    if clusters['is_suspicious']:
        score -= 2.0
    
    # Bonus for many holders (more decentralized)
    holder_count = len(holders)
    if holder_count > 500:
        score += 1.0
    elif holder_count > 200:
        score += 0.5
    
    return max(0.0, min(10.0, round(score, 1)))


# Example usage for REPLACE ME:
"""
# When analyzing a token:

holders = token.get('holders', [])  # List of holder wallets with balances

# Analyze distribution
dist = analyze_holder_distribution(holders)
print(f"Gini index: {dist['gini_index']}")
print(f"Top 5 holders: {dist['top_5_pct']:.1f}%")
print(f"Risk level: {dist['concentration_risk']}")

# Check for clustering
clusters = detect_holder_clusters(holders)
if clusters['is_suspicious']:
    print(f"⚠️  Suspicious clustering detected!")

# Calculate health score
health = calculate_holder_health_score(holders)
print(f"Holder health: {health}/10")

# Use in ML features:
features['gini_index'] = dist['gini_index']
features['top_5_holder_pct'] = dist['top_5_pct']
features['holder_health'] = health
features['is_clustered'] = 1.0 if clusters['is_suspicious'] else 0.0
"""

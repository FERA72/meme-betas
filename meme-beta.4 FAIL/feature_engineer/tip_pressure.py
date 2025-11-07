# feature_engineer/tip_pressure.py
"""
JITO TIP PRESSURE TRACKER - Detects MEV/insider activity

What are Jito tips?
- On Solana, you can pay "tips" to get your transaction processed faster
- Higher tips = someone wants VERY fast execution
- Insiders/whales pay high tips to front-run others

Example:
- Normal trader: $0.001 tip (just wants transaction to work)
- Insider: $0.05 tip (needs to be FIRST to buy)

Rising tip pressure = insiders entering = potential good signal!
"""

import numpy as np
from typing import List, Dict
from collections import deque


def calculate_tip_pressure(transactions: List[Dict], percentile: int = 95) -> Dict[str, float]:
    """
    Analyze Jito tips to detect insider/MEV activity
    
    Args:
        transactions: List of transactions, each with:
                     - 'jito_tip': Tip paid in SOL
                     - 'timestamp': When transaction happened
        percentile: Which percentile to check (95 = top 5% of tips)
    
    Returns:
        Dictionary with:
        - 'tip_95p': 95th percentile tip (how high are the highest tips?)
        - 'tip_mean': Average tip
        - 'tip_max': Highest tip seen
        - 'tip_acceleration': Is tip pressure increasing? (positive = yes)
        - 'high_tip_count': Number of transactions with unusually high tips
    """
    # Extract tips from transactions
    tips = []
    for tx in transactions:
        tip = tx.get('jito_tip', 0) or tx.get('priority_fee', 0)
        if tip > 0:
            tips.append(tip)
    
    # Need at least 10 transactions to analyze
    if not tips or len(tips) < 10:
        return {
            'tip_95p': 0.0,
            'tip_mean': 0.0,
            'tip_max': 0.0,
            'tip_acceleration': 0.0,
            'high_tip_count': 0
        }
    
    # Calculate statistics
    tip_95p = np.percentile(tips, percentile)
    tip_mean = np.mean(tips)
    tip_max = np.max(tips)
    tip_median = np.median(tips)
    
    # Count "high tips" (>2x median)
    high_tip_count = sum(1 for tip in tips if tip > tip_median * 2)
    
    # Calculate tip acceleration (are tips increasing over time?)
    # Split into first half and second half
    if len(tips) >= 20:
        mid = len(tips) // 2
        first_half_mean = np.mean(tips[:mid])
        second_half_mean = np.mean(tips[mid:])
        
        # Acceleration = percent change
        if first_half_mean > 0:
            tip_acceleration = (second_half_mean - first_half_mean) / first_half_mean
        else:
            tip_acceleration = 0.0
    else:
        tip_acceleration = 0.0
    
    return {
        'tip_95p': round(tip_95p, 6),
        'tip_mean': round(tip_mean, 6),
        'tip_max': round(tip_max, 6),
        'tip_acceleration': round(tip_acceleration, 3),
        'high_tip_count': high_tip_count
    }


def detect_tip_spikes(transactions: List[Dict], window_size: int = 20) -> List[Dict]:
    """
    Detect sudden spikes in tip pressure (potential insider activity)
    
    A "spike" = tips suddenly jump 3x above recent average
    
    Args:
        transactions: List of transactions with 'jito_tip' and 'timestamp'
        window_size: How many recent transactions to compare against
    
    Returns:
        List of spike events, each with:
        - 'timestamp': When spike occurred
        - 'spike_multiplier': How many X above normal
        - 'tip_amount': Actual tip paid
    """
    if not transactions or len(transactions) < window_size * 2:
        return []
    
    spikes = []
    tips = deque(maxlen=window_size)
    
    for tx in transactions:
        tip = tx.get('jito_tip', 0) or tx.get('priority_fee', 0)
        timestamp = tx.get('timestamp', 0)
        
        if tip <= 0:
            continue
        
        # Calculate baseline (average of recent tips)
        if len(tips) >= window_size:
            baseline = np.mean(tips)
            
            # Is this tip unusually high?
            if baseline > 0 and tip >= baseline * 3:
                spike_multiplier = tip / baseline
                spikes.append({
                    'timestamp': timestamp,
                    'spike_multiplier': round(spike_multiplier, 2),
                    'tip_amount': round(tip, 6),
                    'baseline': round(baseline, 6)
                })
        
        tips.append(tip)
    
    return spikes


def calculate_tip_distribution_score(transactions: List[Dict]) -> float:
    """
    Score tip distribution (higher = more insider activity)
    
    What we're looking for:
    - Most transactions: Low tips (normal users)
    - A few transactions: VERY high tips (insiders)
    
    This creates a "long tail" distribution = bullish signal
    
    Returns:
        Score 0-10:
        - 0-3: No unusual tip activity
        - 4-6: Some high tips (moderate interest)
        - 7-10: Strong tip pressure (insiders active!)
    """
    tips = [tx.get('jito_tip', 0) or tx.get('priority_fee', 0) 
            for tx in transactions if tx.get('jito_tip', 0) > 0 or tx.get('priority_fee', 0) > 0]
    
    if not tips or len(tips) < 20:
        return 0.0
    
    score = 0.0
    
    # Calculate percentiles
    p50 = np.percentile(tips, 50)  # Median
    p95 = np.percentile(tips, 95)  # Top 5%
    p99 = np.percentile(tips, 99)  # Top 1%
    
    # Check for "long tail" (p95 >> p50)
    if p50 > 0:
        tail_ratio = p95 / p50
        if tail_ratio > 5:  # Top 5% pays 5x median
            score += 4.0
        elif tail_ratio > 3:
            score += 2.0
        elif tail_ratio > 2:
            score += 1.0
    
    # Check for extreme outliers (p99 >> p95)
    if p95 > 0:
        outlier_ratio = p99 / p95
        if outlier_ratio > 3:  # Top 1% pays 3x more than top 5%
            score += 3.0
        elif outlier_ratio > 2:
            score += 2.0
        elif outlier_ratio > 1.5:
            score += 1.0
    
    # Check absolute tip levels
    if p99 > 0.01:  # Top tips > 0.01 SOL (~$2)
        score += 3.0
    elif p99 > 0.005:  # Top tips > 0.005 SOL (~$1)
        score += 1.5
    
    return min(10.0, score)


# Example usage for REPLACE ME:
"""
# In your trading engine, when analyzing a token:

transactions = token.get('recent_transactions', [])  # List of recent txs

# Calculate tip pressure
tip_data = calculate_tip_pressure(transactions)
print(f"Tip pressure 95p: {tip_data['tip_95p']} SOL")
print(f"Tip acceleration: {tip_data['tip_acceleration']:+.1%}")

# Detect spikes
spikes = detect_tip_spikes(transactions)
if spikes:
    print(f"⚠️  {len(spikes)} tip spikes detected! Insiders active?")

# Calculate distribution score
tip_score = calculate_tip_distribution_score(transactions)
if tip_score > 7:
    print(f"🔥 HIGH tip pressure! Score: {tip_score}/10")

# Use in ML features:
features['tip_95p'] = tip_data['tip_95p']
features['tip_acceleration'] = tip_data['tip_acceleration']
features['tip_spike_count'] = len(spikes)
features['tip_distribution_score'] = tip_score
"""

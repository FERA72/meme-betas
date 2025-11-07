# feature_engineer/swap_entropy.py
"""
SWAP ENTROPY DETECTOR - Detects fake volume (wash trading)

What is swap entropy?
- Shannon entropy measures randomness in swap sizes
- Real traders: Many different swap sizes = HIGH entropy
- Bots/wash trading: Same sizes repeated = LOW entropy

Example:
- Real: [$5, $50, $100, $25, $1000] -> High entropy (diverse)
- Fake: [$50, $50, $50, $50, $50] -> Low entropy (same size)

This helps us avoid tokens with fake volume!
"""

import numpy as np
from typing import List, Dict, Optional


def calculate_swap_entropy(swaps: List[Dict], window_sec: int = 30) -> Dict[str, float]:
    """
    Calculate Shannon entropy of swap sizes to detect wash trading
    
    Args:
        swaps: List of swap transactions, each with:
               - 'amount_usd': Dollar amount of swap
               - 'timestamp': When swap happened
        window_sec: Time window to analyze (default 30 seconds)
    
    Returns:
        Dictionary with:
        - 'entropy': 0-10 scale (higher = more authentic)
        - 'swap_count': Number of swaps analyzed
        - 'unique_sizes': Number of different swap sizes
        - 'is_authentic': True if entropy suggests real trading
    """
    # Need at least 5 swaps to calculate entropy
    if not swaps or len(swaps) < 5:
        return {
            'entropy': 0.0,
            'swap_count': 0,
            'unique_sizes': 0,
            'is_authentic': False
        }
    
    # Filter to recent swaps (within time window)
    if window_sec and 'timestamp' in swaps[0]:
        now = max(s['timestamp'] for s in swaps)
        cutoff = now - window_sec
        recent_swaps = [s for s in swaps if s['timestamp'] >= cutoff]
    else:
        recent_swaps = swaps
    
    if len(recent_swaps) < 5:
        return {
            'entropy': 0.0,
            'swap_count': len(recent_swaps),
            'unique_sizes': 0,
            'is_authentic': False
        }
    
    # Extract swap sizes
    sizes = []
    for swap in recent_swaps:
        amount = swap.get('amount_usd', 0)
        if amount > 0:
            sizes.append(amount)
    
    if not sizes:
        return {
            'entropy': 0.0,
            'swap_count': 0,
            'unique_sizes': 0,
            'is_authentic': False
        }
    
    # Create bins for swap sizes (log scale to handle wide range)
    min_size = min(sizes)
    max_size = max(sizes)
    
    # If all sizes are the same -> LOW entropy (suspicious!)
    if max_size == min_size:
        return {
            'entropy': 0.0,
            'swap_count': len(sizes),
            'unique_sizes': 1,
            'is_authentic': False
        }
    
    # Create 10 bins on log scale
    bins = np.logspace(np.log10(min_size), np.log10(max_size), 11)
    
    # Count swaps in each bin
    counts, _ = np.histogram(sizes, bins=bins)
    
    # Remove empty bins
    counts = counts[counts > 0]
    
    # Calculate probabilities
    total = counts.sum()
    probs = counts / total
    
    # Shannon entropy: -sum(p * log2(p))
    entropy_raw = -np.sum(probs * np.log2(probs))
    
    # Normalize to 0-10 scale
    # Max entropy = log2(number of bins)
    max_entropy = np.log2(len(bins) - 1)
    entropy_normalized = (entropy_raw / max_entropy) * 10
    
    # Count unique sizes (within 10% tolerance)
    unique_sizes = len(set(round(s / (s * 0.1)) for s in sizes))
    
    # Consider authentic if:
    # 1. Entropy > 5 (diverse sizes)
    # 2. At least 5 unique sizes
    # 3. More than 10 swaps
    is_authentic = (
        entropy_normalized > 5.0 and
        unique_sizes >= 5 and
        len(sizes) >= 10
    )
    
    return {
        'entropy': round(entropy_normalized, 2),
        'swap_count': len(sizes),
        'unique_sizes': unique_sizes,
        'is_authentic': is_authentic
    }


def calculate_swap_pattern_score(swaps: List[Dict]) -> float:
    """
    Additional pattern analysis - detects bot patterns
    
    Bots often:
    - Trade at exact intervals (every 10 seconds)
    - Use round numbers ($100, $500, $1000)
    - Have perfect symmetry (buy/sell pairs)
    
    Args:
        swaps: List of swap transactions
    
    Returns:
        Score 0-10 (higher = more organic, lower = more bot-like)
    """
    if not swaps or len(swaps) < 10:
        return 5.0  # Neutral score
    
    score = 10.0  # Start at perfect, subtract for suspicious patterns
    
    # Check for round numbers (bots love these)
    amounts = [s.get('amount_usd', 0) for s in swaps if s.get('amount_usd', 0) > 0]
    round_numbers = sum(1 for a in amounts if a in [10, 50, 100, 500, 1000, 5000])
    round_pct = round_numbers / len(amounts)
    
    if round_pct > 0.5:  # More than 50% round numbers
        score -= 3.0
    
    # Check for exact time intervals (bot pattern)
    if 'timestamp' in swaps[0]:
        timestamps = sorted([s['timestamp'] for s in swaps])
        intervals = [timestamps[i+1] - timestamps[i] for i in range(len(timestamps)-1)]
        
        if len(intervals) >= 5:
            # Calculate variance in intervals
            # Low variance = suspicious (too regular)
            mean_interval = np.mean(intervals)
            if mean_interval > 0:
                variance = np.std(intervals) / mean_interval
                if variance < 0.1:  # Very regular timing
                    score -= 3.0
    
    # Check for paired trades (buy/sell symmetry)
    if len(amounts) >= 20:
        # Group by similar amounts
        amount_counts = {}
        for a in amounts:
            rounded = round(a / 10) * 10  # Round to nearest $10
            amount_counts[rounded] = amount_counts.get(rounded, 0) + 1
        
        # If many amounts appear exactly twice (buy + sell pairs)
        pairs = sum(1 for count in amount_counts.values() if count == 2)
        pair_ratio = pairs / len(amount_counts)
        
        if pair_ratio > 0.7:  # More than 70% are pairs
            score -= 2.0
    
    return max(0.0, min(10.0, score))


# Example usage for REPLACE ME:
"""
# In your trading engine, when analyzing a token:

swaps = token.get('recent_swaps', [])  # List of recent swap transactions
entropy_data = calculate_swap_entropy(swaps, window_sec=30)

if entropy_data['is_authentic']:
    print(f"✅ Volume looks real! Entropy: {entropy_data['entropy']}")
else:
    print(f"⚠️  Suspicious volume! Entropy: {entropy_data['entropy']}")

# Use in ML features:
features['swap_entropy'] = entropy_data['entropy']
features['swap_authenticity'] = 1.0 if entropy_data['is_authentic'] else 0.0
"""

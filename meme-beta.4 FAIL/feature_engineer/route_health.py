# feature_engineer/route_health.py
"""
ROUTE HEALTH CHECKER - Ensures we can actually exit our position

What is route health?
- When you sell, you need liquidity to exit
- Single pool can be drained or locked
- Multiple exit routes = safer (can sell on different DEXs)

Example:
- Token has 1 pool with $5k: RISKY (if pool dies, you're stuck!)
- Token has 3 pools totaling $20k: SAFE (multiple exit paths)

This prevents us from getting stuck in positions we can't exit!
"""

from typing import List, Dict, Optional, Any
import numpy as np


def check_route_health(pools: List[Dict], position_size_usd: float = 50.0) -> Dict[str, Any]:
    """
    Check if we have healthy exit routes
    
    A healthy route needs:
    1. Sufficient liquidity (can sell without huge slippage)
    2. Multiple pools (backup if one fails)
    3. Active trading (pools aren't dead)
    
    Args:
        pools: List of liquidity pools, each with:
               - 'dex': Which DEX (Raydium, Orca, etc)
               - 'liquidity_usd': Liquidity in pool
               - 'volume_24h': 24h trading volume
               - 'last_trade_minutes': Minutes since last trade
        position_size_usd: Size of position we need to exit
    
    Returns:
        Dictionary with:
        - 'is_healthy': True if routes are good
        - 'pool_count': Number of active pools
        - 'total_liquidity': Total liquidity across all pools
        - 'deepest_pool': Largest pool liquidity
        - 'can_exit_single_pool': True if can exit on one pool
        - 'recommended_route': Which pool(s) to use for exit
        - 'exit_difficulty': 'EASY' / 'MEDIUM' / 'HARD' / 'IMPOSSIBLE'
    """
    if not pools:
        return {
            'is_healthy': False,
            'pool_count': 0,
            'total_liquidity': 0.0,
            'deepest_pool': 0.0,
            'can_exit_single_pool': False,
            'recommended_route': None,
            'exit_difficulty': 'IMPOSSIBLE'
        }
    
    # Filter to active pools (traded in last 30 minutes)
    active_pools = [
        p for p in pools 
        if p.get('last_trade_minutes', 999) < 30 and p.get('liquidity_usd', 0) > 0
    ]
    
    if not active_pools:
        return {
            'is_healthy': False,
            'pool_count': 0,
            'total_liquidity': 0.0,
            'deepest_pool': 0.0,
            'can_exit_single_pool': False,
            'recommended_route': None,
            'exit_difficulty': 'IMPOSSIBLE'
        }
    
    # Calculate metrics
    pool_count = len(active_pools)
    total_liquidity = sum(p.get('liquidity_usd', 0) for p in active_pools)
    deepest_pool = max(p.get('liquidity_usd', 0) for p in active_pools)
    
    # Can we exit on single pool?
    # Need pool liquidity > position_size * 100 for <1% impact
    can_exit_single_pool = deepest_pool > position_size_usd * 100
    
    # Sort pools by liquidity (best first)
    sorted_pools = sorted(active_pools, key=lambda p: p.get('liquidity_usd', 0), reverse=True)
    
    # Determine exit difficulty
    if can_exit_single_pool and pool_count >= 2:
        exit_difficulty = 'EASY'  # Multiple good options
        is_healthy = True
    elif can_exit_single_pool or (pool_count >= 2 and total_liquidity > position_size_usd * 80):
        exit_difficulty = 'MEDIUM'  # Can exit but might need to split
        is_healthy = True
    elif total_liquidity > position_size_usd * 40:
        exit_difficulty = 'HARD'  # Can exit but with significant slippage
        is_healthy = False
    else:
        exit_difficulty = 'IMPOSSIBLE'  # Not enough liquidity
        is_healthy = False
    
    # Recommend route
    if can_exit_single_pool:
        # Use single deepest pool
        recommended_route = {
            'type': 'single',
            'dex': sorted_pools[0].get('dex', 'unknown'),
            'expected_slippage_pct': (position_size_usd / deepest_pool) * 100
        }
    elif pool_count >= 2:
        # Split across multiple pools
        recommended_route = {
            'type': 'split',
            'pools': [
                {
                    'dex': p.get('dex', 'unknown'),
                    'allocation_pct': (p.get('liquidity_usd', 0) / total_liquidity) * 100
                }
                for p in sorted_pools[:3]  # Top 3 pools
            ],
            'expected_slippage_pct': (position_size_usd / total_liquidity) * 100
        }
    else:
        recommended_route = None
    
    return {
        'is_healthy': is_healthy,
        'pool_count': pool_count,
        'total_liquidity': round(total_liquidity, 2),
        'deepest_pool': round(deepest_pool, 2),
        'can_exit_single_pool': can_exit_single_pool,
        'recommended_route': recommended_route,
        'exit_difficulty': exit_difficulty
    }


def calculate_exit_depth_score(pools: List[Dict], levels: List[float] = [50, 100, 200]) -> Dict[str, float]:
    """
    Calculate "depth score" - how much liquidity at different levels
    
    Checks if we can exit at multiple position sizes:
    - $50 position: Easy to exit?
    - $100 position: Still OK?
    - $200 position: Getting difficult?
    
    Args:
        pools: List of pools with liquidity
        levels: Position sizes to test ($50, $100, $200)
    
    Returns:
        Dictionary with scores for each level (0-10)
        Higher = easier to exit at that size
    """
    scores = {}
    
    for level in levels:
        health = check_route_health(pools, position_size_usd=level)
        
        # Convert difficulty to score
        difficulty_scores = {
            'EASY': 10.0,
            'MEDIUM': 6.0,
            'HARD': 3.0,
            'IMPOSSIBLE': 0.0
        }
        
        score = difficulty_scores.get(health['exit_difficulty'], 5.0)
        scores[f'depth_{int(level)}'] = score
    
    # Overall depth score (average)
    scores['overall_depth'] = sum(scores.values()) / len(scores)
    
    return scores


def detect_liquidity_fragmentation(pools: List[Dict]) -> Dict[str, Any]:
    """
    Detect if liquidity is too fragmented
    
    Fragmentation = liquidity spread across many small pools
    Problem: Hard to exit, each pool has little liquidity
    
    Better: Liquidity concentrated in 1-2 large pools
    
    Returns:
        Dictionary with:
        - 'is_fragmented': True if liquidity too spread out
        - 'fragmentation_score': 0-10 (higher = more fragmented)
        - 'largest_pool_pct': % of liquidity in largest pool
    """
    if not pools or len(pools) < 2:
        return {
            'is_fragmented': False,
            'fragmentation_score': 0.0,
            'largest_pool_pct': 100.0
        }
    
    # Calculate total liquidity
    liquidities = [p.get('liquidity_usd', 0) for p in pools]
    total_liq = sum(liquidities)
    
    if total_liq == 0:
        return {
            'is_fragmented': False,
            'fragmentation_score': 0.0,
            'largest_pool_pct': 0.0
        }
    
    # What % is in largest pool?
    largest_pool_pct = (max(liquidities) / total_liq) * 100
    
    # Calculate Herfindahl index (concentration measure)
    # HHI = sum of squared market shares
    # HHI close to 1 = concentrated (good!)
    # HHI close to 0 = fragmented (bad!)
    shares = [liq / total_liq for liq in liquidities]
    hhi = sum(s ** 2 for s in shares)
    
    # Convert HHI to fragmentation score
    # HHI of 1 = 0 fragmentation
    # HHI of 0 = 10 fragmentation
    fragmentation_score = (1 - hhi) * 10
    
    # Consider fragmented if:
    # - Fragmentation score > 6
    # - OR largest pool < 50% of total
    is_fragmented = (fragmentation_score > 6.0 or largest_pool_pct < 50)
    
    return {
        'is_fragmented': is_fragmented,
        'fragmentation_score': round(fragmentation_score, 2),
        'largest_pool_pct': round(largest_pool_pct, 2),
        'herfindahl_index': round(hhi, 4)
    }


def estimate_worst_case_slippage(pools: List[Dict], position_size_usd: float = 50.0) -> Dict[str, float]:
    """
    Estimate worst-case slippage if we need to exit NOW
    
    Worst case = what if largest pool suddenly disappears?
    Can we still exit on remaining pools?
    
    This is important for risk management!
    
    Returns:
        Dictionary with:
        - 'normal_slippage': Expected slippage (%)
        - 'worst_case_slippage': If largest pool fails (%)
        - 'is_acceptable': True if worst case is still OK
    """
    if not pools:
        return {
            'normal_slippage': 100.0,
            'worst_case_slippage': 100.0,
            'is_acceptable': False
        }
    
    # Sort by liquidity
    sorted_pools = sorted(pools, key=lambda p: p.get('liquidity_usd', 0), reverse=True)
    
    # Normal case: use all pools
    total_liq = sum(p.get('liquidity_usd', 0) for p in sorted_pools)
    normal_slippage = (position_size_usd / total_liq) * 100 if total_liq > 0 else 100.0
    
    # Worst case: largest pool gone, use remaining
    if len(sorted_pools) > 1:
        backup_liq = sum(p.get('liquidity_usd', 0) for p in sorted_pools[1:])
        worst_case_slippage = (position_size_usd / backup_liq) * 100 if backup_liq > 0 else 100.0
    else:
        # Only one pool, worst case is 100% (can't exit)
        worst_case_slippage = 100.0
    
    # Acceptable if worst case < 5% slippage
    is_acceptable = worst_case_slippage < 5.0
    
    return {
        'normal_slippage': round(normal_slippage, 2),
        'worst_case_slippage': round(worst_case_slippage, 2),
        'is_acceptable': is_acceptable
    }


# Example usage for REPLACE ME:
"""
# Before entering a trade, check if we can exit:

pools = token.get('pools', [])  # List of liquidity pools for this token
position_size = 50.0  # Planning to buy $50

# Check route health
health = check_route_health(pools, position_size)

if not health['is_healthy']:
    print(f"❌ Cannot safely exit! Difficulty: {health['exit_difficulty']}")
    # Don't enter this trade
else:
    print(f"✅ Exit routes look good!")
    print(f"   Pools: {health['pool_count']}")
    print(f"   Total liquidity: ${health['total_liquidity']:.2f}")
    print(f"   Can exit on single pool: {health['can_exit_single_pool']}")

# Check depth at multiple levels
depth_scores = calculate_exit_depth_score(pools)
print(f"Exit depth scores: {depth_scores}")

# Check fragmentation
frag = detect_liquidity_fragmentation(pools)
if frag['is_fragmented']:
    print(f"⚠️  Liquidity is fragmented (score: {frag['fragmentation_score']}/10)")

# Estimate worst case
worst_case = estimate_worst_case_slippage(pools, position_size)
if not worst_case['is_acceptable']:
    print(f"⚠️  Worst-case slippage: {worst_case['worst_case_slippage']:.1f}%")

# Use in ML features:
features['route_healthy'] = 1.0 if health['is_healthy'] else 0.0
features['pool_count'] = health['pool_count']
features['total_exit_liquidity'] = health['total_liquidity']
features['exit_difficulty_easy'] = 1.0 if health['exit_difficulty'] == 'EASY' else 0.0
features['fragmentation_score'] = frag['fragmentation_score']
features['worst_case_slippage'] = worst_case['worst_case_slippage']
"""

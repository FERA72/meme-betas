# feature_engineer/amm_impact.py
"""
AMM PRICE IMPACT CALCULATOR - Predicts slippage before trading

What is AMM impact?
- AMMs (Automated Market Makers) use formula: x * y = k
- When you buy, you remove tokens (x decreases) -> price goes UP
- Larger buy relative to liquidity = MORE price impact

Example:
- Pool has 1,000,000 tokens and $10,000
- You buy $50 worth -> 0.5% of pool -> ~0.5% price impact (OK)
- You buy $1000 worth -> 10% of pool -> ~11% price impact (BAD!)

We REJECT trades if impact > 0.6% to avoid bad fills!
"""

import numpy as np
from typing import Dict, Tuple, List


def calculate_price_impact(
    buy_amount_usd: float,
    liquidity_usd: float,
    use_constant_product: bool = True
) -> Dict[str, float]:
    """
    Calculate expected price impact for a trade
    
    Uses constant product formula: x * y = k
    Where x = token reserve, y = USD reserve
    
    Args:
        buy_amount_usd: How much USD you want to spend
        liquidity_usd: Total liquidity in pool
        use_constant_product: Use x*y=k formula (True) or linear approximation (False)
    
    Returns:
        Dictionary with:
        - 'impact_pct': Price impact as percentage (5.0 = 5%)
        - 'effective_price_multiplier': Your actual price vs mid price (1.05 = 5% worse)
        - 'tokens_received_ratio': How many tokens you get vs perfect fill (0.95 = 5% less)
        - 'is_acceptable': True if impact < 0.6%
    """
    if liquidity_usd <= 0 or buy_amount_usd <= 0:
        return {
            'impact_pct': 0.0,
            'effective_price_multiplier': 1.0,
            'tokens_received_ratio': 1.0,
            'is_acceptable': True
        }
    
    # What fraction of the pool are we trying to buy?
    pool_fraction = buy_amount_usd / liquidity_usd
    
    if use_constant_product:
        # === CONSTANT PRODUCT FORMULA (accurate) ===
        # x * y = k
        # If we add Δy USD, we get Δx tokens where:
        # (x - Δx) * (y + Δy) = k = x * y
        # Solving: Δx = x * Δy / (y + Δy)
        
        # Simplify by assuming reserves are balanced (x ≈ y in value)
        # Then: impact = 1 - (1 / (1 + pool_fraction))
        impact_pct = (1 - (1 / (1 + pool_fraction))) * 100
        
        # How much worse is our price vs mid?
        # We pay pool_fraction but get less than pool_fraction of tokens
        effective_price_multiplier = 1 + impact_pct / 100
        
        # How many tokens do we actually get?
        tokens_received_ratio = 1 / effective_price_multiplier
        
    else:
        # === LINEAR APPROXIMATION (faster but less accurate) ===
        # For small trades: impact ≈ pool_fraction / 2
        impact_pct = (pool_fraction / 2) * 100
        effective_price_multiplier = 1 + impact_pct / 100
        tokens_received_ratio = 1 - impact_pct / 100
    
    # Is this acceptable? We reject if impact > 0.6%
    is_acceptable = impact_pct < 0.6
    
    return {
        'impact_pct': round(impact_pct, 4),
        'effective_price_multiplier': round(effective_price_multiplier, 4),
        'tokens_received_ratio': round(tokens_received_ratio, 4),
        'is_acceptable': is_acceptable
    }


def calculate_max_trade_size(
    liquidity_usd: float,
    max_impact_pct: float = 0.6
) -> float:
    """
    Calculate maximum trade size for given impact tolerance
    
    Args:
        liquidity_usd: Total liquidity in pool
        max_impact_pct: Maximum acceptable impact (default 0.6%)
    
    Returns:
        Maximum trade size in USD
    """
    if liquidity_usd <= 0:
        return 0.0
    
    # Solve constant product formula for Δy:
    # impact = 1 - (1 / (1 + Δy/y))
    # Rearranging: Δy = y * impact / (1 - impact)
    
    impact_fraction = max_impact_pct / 100
    max_trade = liquidity_usd * impact_fraction / (1 - impact_fraction)
    
    return max_trade


def calculate_slippage_estimate(
    buy_amount_usd: float,
    liquidity_usd: float,
    volatility: float = 1.0
) -> Dict[str, float]:
    """
    Estimate total slippage including:
    - Price impact (from AMM formula)
    - Market volatility (price might move while tx processes)
    - Network latency (delay between submit and execution)
    
    Args:
        buy_amount_usd: Trade size
        liquidity_usd: Pool liquidity
        volatility: Volatility multiplier (1.0 = normal, 2.0 = high volatility)
    
    Returns:
        Dictionary with:
        - 'base_impact': Price impact from AMM
        - 'volatility_slippage': Additional slippage from price movement
        - 'latency_slippage': Additional slippage from network delay
        - 'total_slippage': Sum of all slippage sources
    """
    # Calculate base AMM impact
    impact_data = calculate_price_impact(buy_amount_usd, liquidity_usd)
    base_impact = impact_data['impact_pct']
    
    # Volatility slippage (price moves during transaction)
    # Higher volatility = more price movement = more slippage
    # Typical range: 0.1% - 0.5%
    volatility_slippage = 0.2 * volatility
    
    # Latency slippage (network delay)
    # Solana is fast (~400ms), but price can still move
    # Typical: 0.05% - 0.2%
    latency_slippage = 0.1 * volatility
    
    # Total slippage
    total_slippage = base_impact + volatility_slippage + latency_slippage
    
    return {
        'base_impact': round(base_impact, 3),
        'volatility_slippage': round(volatility_slippage, 3),
        'latency_slippage': round(latency_slippage, 3),
        'total_slippage': round(total_slippage, 3)
    }


def calculate_optimal_trade_split(
    total_amount_usd: float,
    liquidity_usd: float,
    max_impact_per_trade: float = 0.5
) -> List[float]:
    """
    Split large trade into multiple smaller trades to reduce impact
    
    Example:
    - Want to buy $100, but max safe trade is $25
    - Returns: [25, 25, 25, 25] (4 trades of $25 each)
    
    Args:
        total_amount_usd: Total amount you want to trade
        liquidity_usd: Pool liquidity
        max_impact_per_trade: Max impact per individual trade (%)
    
    Returns:
        List of trade sizes
    """
    # Calculate max safe trade size
    max_trade = calculate_max_trade_size(liquidity_usd, max_impact_per_trade)
    
    # If total amount fits in one trade, don't split
    if total_amount_usd <= max_trade:
        return [total_amount_usd]
    
    # Calculate how many trades we need
    num_trades = int(np.ceil(total_amount_usd / max_trade))
    
    # Split evenly
    trade_size = total_amount_usd / num_trades
    
    return [trade_size] * num_trades


# Example usage for REPLACE ME:
"""
# Before entering a trade:

buy_amount = 50.0  # Want to buy $50
liquidity = token.get('liquidity_usd', 10000)

# Check price impact
impact = calculate_price_impact(buy_amount, liquidity)

if impact['is_acceptable']:
    print(f"✅ Impact OK: {impact['impact_pct']:.2f}%")
    # Execute trade
else:
    print(f"❌ Impact TOO HIGH: {impact['impact_pct']:.2f}%")
    # Reject trade or split into smaller pieces
    
    # Option 1: Reduce trade size
    max_safe = calculate_max_trade_size(liquidity)
    print(f"Max safe trade: ${max_safe:.2f}")
    
    # Option 2: Split into multiple trades
    splits = calculate_optimal_trade_split(buy_amount, liquidity)
    print(f"Split into {len(splits)} trades of ${splits[0]:.2f} each")

# Estimate total slippage
slippage = calculate_slippage_estimate(buy_amount, liquidity, volatility=1.5)
print(f"Expected total slippage: {slippage['total_slippage']:.2f}%")

# Use in ML features:
features['price_impact'] = impact['impact_pct']
features['trade_feasible'] = 1.0 if impact['is_acceptable'] else 0.0
features['slippage_total'] = slippage['total_slippage']
"""

# feature_engineer/feature_collector.py
"""
INTEGRATED FEATURE COLLECTOR - Combines all feature engineering modules

This is the MASTER module that uses:
- Swap entropy (detect fake volume)
- Tip pressure (detect insider activity)
- AMM impact (price impact calculation)
- Holder topology (whale concentration)
- Deployer lineage (rug history)
- Route health (exit liquidity)
- Migration detection (rug vs legit)
- Smart wallet graph (profitable wallets)

ALL FEATURES IN ONE PLACE!
"""

from typing import Dict, List, Optional
import numpy as np

# Import all feature modules
from .swap_entropy import calculate_swap_entropy, calculate_swap_pattern_score
from .tip_pressure import calculate_tip_pressure, calculate_tip_distribution_score, detect_tip_spikes
from .amm_impact import calculate_price_impact, calculate_slippage_estimate
from .holder_topology import analyze_holder_distribution, calculate_holder_health_score
from .deployer_lineage import get_tracker
from .route_health import check_route_health, calculate_exit_depth_score, detect_liquidity_fragmentation
from .migration_detector import detect_migration, detect_pump_fun_graduation, calculate_migration_health_score


def collect_all_features(token: Dict) -> Dict[str, float]:
    """
    Collect ALL features for a token
    
    This creates a comprehensive feature set with 50+ measurements!
    
    Args:
        token: Token data with all available information
    
    Returns:
        Dictionary with 50+ features ready for ML model
    """
    features = {}
    
    # === BASIC FEATURES (10) ===
    features['price_usd'] = token.get('price_usd', 0.00001)
    features['price_log'] = np.log10(features['price_usd'] + 1e-10)
    features['market_cap_usd'] = token.get('market_cap_usd', 0)
    features['market_cap_log'] = np.log10(features['market_cap_usd'] + 1)
    features['liquidity_usd'] = token.get('liquidity_usd', 0)
    features['liquidity_log'] = np.log10(features['liquidity_usd'] + 1)
    features['volume_24h'] = token.get('volume_24h_usd', 0)
    features['volume_24h_log'] = np.log10(features['volume_24h'] + 1)
    features['age_minutes'] = token.get('age_minutes', 0)
    features['age_hours'] = features['age_minutes'] / 60.0
    
    # === SWAP ENTROPY (4) ===
    swaps = token.get('recent_swaps', [])
    if swaps:
        entropy_data = calculate_swap_entropy(swaps, window_sec=30)
        features['swap_entropy'] = entropy_data['entropy']
        features['swap_count'] = entropy_data['swap_count']
        features['swap_unique_sizes'] = entropy_data['unique_sizes']
        features['swap_is_authentic'] = 1.0 if entropy_data['is_authentic'] else 0.0
        
        # Pattern score
        features['swap_pattern_score'] = calculate_swap_pattern_score(swaps)
    else:
        features['swap_entropy'] = 0.0
        features['swap_count'] = 0
        features['swap_unique_sizes'] = 0
        features['swap_is_authentic'] = 0.0
        features['swap_pattern_score'] = 5.0
    
    # === TIP PRESSURE (5) ===
    transactions = token.get('recent_transactions', [])
    if transactions:
        tip_data = calculate_tip_pressure(transactions)
        features['tip_95p'] = tip_data['tip_95p']
        features['tip_mean'] = tip_data['tip_mean']
        features['tip_max'] = tip_data['tip_max']
        features['tip_acceleration'] = tip_data['tip_acceleration']
        features['high_tip_count'] = tip_data['high_tip_count']
        
        # Distribution score
        features['tip_distribution_score'] = calculate_tip_distribution_score(transactions)
        
        # Tip spikes
        spikes = detect_tip_spikes(transactions)
        features['tip_spike_count'] = len(spikes)
    else:
        features['tip_95p'] = 0.0
        features['tip_mean'] = 0.0
        features['tip_max'] = 0.0
        features['tip_acceleration'] = 0.0
        features['high_tip_count'] = 0
        features['tip_distribution_score'] = 0.0
        features['tip_spike_count'] = 0
    
    # === AMM IMPACT (4) ===
    position_size = 50.0  # Default position size
    liquidity = token.get('liquidity_usd', 10000)
    
    impact_data = calculate_price_impact(position_size, liquidity)
    features['price_impact_pct'] = impact_data['impact_pct']
    features['price_impact_ok'] = 1.0 if impact_data['is_acceptable'] else 0.0
    
    slippage_data = calculate_slippage_estimate(position_size, liquidity, volatility=1.0)
    features['slippage_total'] = slippage_data['total_slippage']
    features['slippage_base'] = slippage_data['base_impact']
    
    # === HOLDER TOPOLOGY (6) ===
    holders = token.get('holders', [])
    if holders and len(holders) >= 10:
        dist = analyze_holder_distribution(holders)
        features['gini_index'] = dist['gini_index']
        features['top_1_holder_pct'] = dist['top_1_pct']
        features['top_5_holders_pct'] = dist['top_5_pct']
        features['holder_count'] = dist['holder_count']
        
        # Health score
        features['holder_health'] = calculate_holder_health_score(holders)
        
        # Concentration risk
        risk_mapping = {'LOW': 0, 'MEDIUM': 1, 'HIGH': 2, 'CRITICAL': 3}
        features['concentration_risk_level'] = risk_mapping.get(dist['concentration_risk'], 1)
    else:
        features['gini_index'] = 0.5
        features['top_1_holder_pct'] = 0.0
        features['top_5_holders_pct'] = 0.0
        features['holder_count'] = 0
        features['holder_health'] = 5.0
        features['concentration_risk_level'] = 1
    
    # === DEPLOYER LINEAGE (5) ===
    deployer = token.get('deployer_address')
    if deployer:
        tracker = get_tracker()
        deployer_data = tracker.get_deployer_score(deployer)
        
        features['deployer_score'] = deployer_data['score']
        features['deployer_rug_count'] = deployer_data['rug_count']
        features['deployer_success_count'] = deployer_data['success_count']
        features['deployer_success_rate'] = deployer_data['success_rate']
        features['is_serial_rugger'] = 1.0 if deployer_data['is_serial_rugger'] else 0.0
    else:
        features['deployer_score'] = 50.0
        features['deployer_rug_count'] = 0
        features['deployer_success_count'] = 0
        features['deployer_success_rate'] = 0.0
        features['is_serial_rugger'] = 0.0
    
    # === ROUTE HEALTH (6) ===
    pools = token.get('pools', [])
    if pools:
        health = check_route_health(pools, position_size)
        features['route_healthy'] = 1.0 if health['is_healthy'] else 0.0
        features['pool_count'] = health['pool_count']
        features['total_exit_liquidity'] = health['total_liquidity']
        
        # Exit difficulty
        diff_mapping = {'EASY': 3, 'MEDIUM': 2, 'HARD': 1, 'IMPOSSIBLE': 0}
        features['exit_difficulty'] = diff_mapping.get(health['exit_difficulty'], 1)
        
        # Depth scores
        depth = calculate_exit_depth_score(pools)
        features['exit_depth_overall'] = depth['overall_depth']
        
        # Fragmentation
        frag = detect_liquidity_fragmentation(pools)
        features['liquidity_fragmented'] = 1.0 if frag['is_fragmented'] else 0.0
    else:
        features['route_healthy'] = 0.0
        features['pool_count'] = 0
        features['total_exit_liquidity'] = 0.0
        features['exit_difficulty'] = 0
        features['exit_depth_overall'] = 0.0
        features['liquidity_fragmented'] = 1.0
    
    # === MIGRATION (5) ===
    # Check for migration
    old_pool = token.get('previous_pool')
    new_pool = token.get('current_pool')
    
    if old_pool and new_pool:
        holders_before = token.get('holders_snapshot_before', [])
        holders_after = holders
        
        migration = detect_migration(old_pool, new_pool, holders_before, holders_after)
        
        features['has_migrated'] = 1.0 if migration['is_migration'] else 0.0
        features['migration_is_rug'] = 1.0 if migration.get('migration_type') == 'RUG' else 0.0
        features['migration_holder_continuity'] = migration.get('holder_continuity_pct', 0)
        features['migration_lp_ratio'] = migration.get('lp_ratio', 1.0)
        features['migration_risk'] = migration.get('risk_score', 5.0)
    else:
        features['has_migrated'] = 0.0
        features['migration_is_rug'] = 0.0
        features['migration_holder_continuity'] = 0.0
        features['migration_lp_ratio'] = 1.0
        features['migration_risk'] = 0.0
    
    # Check Pump.fun graduation
    graduation = detect_pump_fun_graduation(token, pools)
    features['is_pumpfun_graduation'] = 1.0 if graduation['is_graduated'] else 0.0
    
    # === BUY/SELL PRESSURE (4) ===
    buy_count = token.get('buy_count_24h', 0)
    sell_count = token.get('sell_count_24h', 0)
    total_txns = buy_count + sell_count
    
    features['buy_sell_ratio'] = buy_count / max(sell_count, 1)
    features['buy_ratio'] = buy_count / max(total_txns, 1)
    features['unique_buyers'] = token.get('unique_buyers_24h', 0)
    features['unique_sellers'] = token.get('unique_sellers_24h', 0)
    
    # === MOMENTUM (3) ===
    features['price_change_1h'] = token.get('price_change_1h', 0) / 100.0
    features['price_change_6h'] = token.get('price_change_6h', 0) / 100.0
    features['price_change_24h'] = token.get('price_change_24h', 0) / 100.0
    
    # === BONDING CURVE (for Pump.fun) (2) ===
    features['bonding_curve_progress'] = token.get('bonding_curve_progress', 0) / 100.0
    features['bonding_curve_velocity'] = token.get('bonding_curve_velocity', 0) / 10.0
    
    # === SOURCE FLAGS (3) ===
    source = token.get('source', 'unknown').lower()
    features['source_pumpfun'] = 1.0 if 'pumpfun' in source else 0.0
    features['source_raydium'] = 1.0 if 'raydium' in source else 0.0
    features['source_birdeye'] = 1.0 if 'birdeye' in source else 0.0
    
    return features


def get_feature_importance_map() -> Dict[str, str]:
    """
    Map feature names to human-readable descriptions
    
    This helps explain what each feature means!
    
    Returns:
        Dictionary mapping feature names to descriptions
    """
    return {
        # Basic
        'price_usd': 'Current price in USD',
        'market_cap_usd': 'Total market capitalization',
        'liquidity_usd': 'Total liquidity across all pools',
        'volume_24h': '24 hour trading volume',
        'age_minutes': 'Token age in minutes',
        
        # Swap entropy
        'swap_entropy': 'Volume authenticity score (0-10)',
        'swap_is_authentic': 'Volume appears real (not wash trading)',
        'swap_pattern_score': 'Bot pattern detection (0-10)',
        
        # Tip pressure
        'tip_95p': '95th percentile Jito tip (SOL)',
        'tip_acceleration': 'Rate of tip increase',
        'tip_distribution_score': 'Insider activity score (0-10)',
        'tip_spike_count': 'Number of unusual tip spikes',
        
        # AMM impact
        'price_impact_pct': 'Expected price impact for $50 trade',
        'price_impact_ok': 'Impact is acceptable (<0.6%)',
        'slippage_total': 'Total expected slippage',
        
        # Holder topology
        'gini_index': 'Holder inequality (0=equal, 1=concentrated)',
        'top_1_holder_pct': '% owned by largest holder',
        'top_5_holders_pct': '% owned by top 5 holders',
        'holder_health': 'Overall holder health (0-10)',
        
        # Deployer
        'deployer_score': 'Deployer reputation (0-100)',
        'deployer_rug_count': 'Previous rugs by this dev',
        'is_serial_rugger': 'Known scammer',
        
        # Route health
        'route_healthy': 'Exit routes are healthy',
        'pool_count': 'Number of liquidity pools',
        'exit_difficulty': 'How hard to exit (0-3)',
        'liquidity_fragmented': 'Liquidity too spread out',
        
        # Migration
        'has_migrated': 'Token has migrated pools',
        'migration_is_rug': 'Migration appears to be rug',
        'is_pumpfun_graduation': 'Graduated from Pump.fun',
        
        # Pressure
        'buy_sell_ratio': 'Buys / Sells',
        'buy_ratio': 'Buy transactions / Total',
        
        # Momentum
        'price_change_1h': '1 hour price change',
        'price_change_6h': '6 hour price change',
        'price_change_24h': '24 hour price change'
    }


# Example usage for REPLACE ME:
"""
# When evaluating a token:

token = {
    'mint': '...',
    'price_usd': 0.00123,
    'liquidity_usd': 12000,
    'recent_swaps': [...],
    'recent_transactions': [...],
    'holders': [...],
    # ... all other token data
}

# Collect ALL features
features = collect_all_features(token)

print(f"Collected {len(features)} features!")
print("Sample features:")
print(f"  Swap entropy: {features['swap_entropy']}")
print(f"  Tip pressure: {features['tip_distribution_score']}")
print(f"  Holder health: {features['holder_health']}")
print(f"  Deployer score: {features['deployer_score']}")

# Use in ML model:
# feature_vector = [features[key] for key in sorted(features.keys())]
# prediction = model.predict(feature_vector)
"""

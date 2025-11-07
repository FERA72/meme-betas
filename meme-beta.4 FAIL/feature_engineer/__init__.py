# feature_engineer/__init__.py
"""
Feature Engineering Module - Advanced token analysis

This module provides 50+ features for ML model:
- Swap entropy (detect fake volume)
- Tip pressure (detect insider activity)
- AMM impact (price impact calculation)
- Holder topology (whale concentration)
- Deployer lineage (rug history tracking)
- Route health (exit liquidity analysis)
- Migration detection (rug vs legit migrations)
"""

from .feature_collector import collect_all_features, get_feature_importance_map
from .swap_entropy import calculate_swap_entropy
from .tip_pressure import calculate_tip_pressure
from .amm_impact import calculate_price_impact
from .holder_topology import analyze_holder_distribution
from .deployer_lineage import get_tracker
from .route_health import check_route_health
from .migration_detector import detect_migration

__all__ = [
    'collect_all_features',
    'get_feature_importance_map',
    'calculate_swap_entropy',
    'calculate_tip_pressure',
    'calculate_price_impact',
    'analyze_holder_distribution',
    'get_tracker',
    'check_route_health',
    'detect_migration'
]

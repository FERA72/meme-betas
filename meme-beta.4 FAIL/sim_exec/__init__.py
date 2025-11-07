# __init__.py
"""
Execution simulator for realistic fills

This module provides:
- Latency modeling (200-800ms delays)
- Bundle failure simulation (5% failure rate)
- AMM price impact calculation
- Dynamic slippage (1-3%)
- Jito tip modeling
- Pre-sell testing
- LP cooldown enforcement
"""

from .simulator import ExecutionSimulator, ExecutionResult, TxStatus, create_simulator

__all__ = [
    'ExecutionSimulator',
    'ExecutionResult',
    'TxStatus',
    'create_simulator'
]

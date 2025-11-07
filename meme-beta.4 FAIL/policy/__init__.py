# __init__.py
"""
Policy module for trading decisions

This module provides:
- Micro-entry strategy (3 staged entries)
- Scale-out exits (take profits in stages)
- ATR trailing stops
- Re-entry logic
- Risk-adjusted position sizing
"""

from .policy import TradingPolicy, Action, PositionState, create_policy

__all__ = [
    'TradingPolicy',
    'Action',
    'PositionState',
    'create_policy'
]

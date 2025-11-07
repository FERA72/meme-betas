# live_trader/__init__.py
"""
Live Trading Simulator

Runs real-time simulations on scanned tokens:
- Simulates buy/sell decisions
- Tracks PnL in real-time
- Learns from outcomes
- No future data (pure live simulation)
"""

from .engine import LiveTradingEngine
from .position import Position, PositionStatus
from .tracker import OutcomeTracker
from .dashboard import Dashboard

__all__ = [
    "LiveTradingEngine",
    "Position",
    "PositionStatus",
    "OutcomeTracker",
    "Dashboard"
]

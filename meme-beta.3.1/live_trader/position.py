# live_trader/position.py
"""
Position tracking for live simulations
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

class PositionStatus(Enum):
    """Position status"""
    OPEN = "open"
    CLOSED = "closed"
    RUGGED = "rugged"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    TIME_EXIT = "time_exit"


@dataclass
class Position:
    """Represents a trading position"""
    
    # Identity
    coin_id: int
    mint: str
    symbol: str
    
    # Entry
    entry_time: datetime
    entry_price: float
    entry_score: float
    position_size_usd: float
    
    # Current state
    status: PositionStatus = PositionStatus.OPEN
    current_price: float = 0.0
    last_update: Optional[datetime] = None
    
    # Exit
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None
    
    # PnL tracking
    pnl_usd: float = 0.0
    pnl_pct: float = 0.0
    max_profit_pct: float = 0.0
    max_drawdown_pct: float = 0.0
    
    # Metrics
    hold_duration_min: float = 0.0
    price_changes: list = None
    
    def __post_init__(self):
        if self.price_changes is None:
            self.price_changes = []
        self.current_price = self.entry_price
        self.last_update = self.entry_time
    
    def update_price(self, new_price: float, timestamp: datetime):
        """Update current price and calculate metrics"""
        self.current_price = new_price
        self.last_update = timestamp
        
        # Calculate current PnL INCLUDING EXIT FEES
        # Exit fee: 0.75% (0.25% Raydium + 0.5% slippage)
        exit_fee_pct = 0.75
        
        # If we sold now, we'd get: position_value * (1 - exit_fee_pct/100)
        position_value = self.position_size_usd * (new_price / self.entry_price)
        net_value_after_exit = position_value * (1 - exit_fee_pct / 100)
        
        # PnL = what we'd get back - what we spent
        self.pnl_usd = net_value_after_exit - self.position_size_usd
        self.pnl_pct = (self.pnl_usd / self.position_size_usd) * 100
        
        # Track max profit/drawdown
        if self.pnl_pct > self.max_profit_pct:
            self.max_profit_pct = self.pnl_pct
        
        if self.pnl_pct < self.max_drawdown_pct:
            self.max_drawdown_pct = self.pnl_pct
        
        # Track price history
        self.price_changes.append({
            'timestamp': timestamp,
            'price': new_price,
            'pnl_pct': self.pnl_pct
        })
        
        # Update hold duration
        self.hold_duration_min = (timestamp - self.entry_time).total_seconds() / 60
    
    def close(self, exit_price: float, exit_reason: str, timestamp: datetime):
        """Close the position"""
        self.status = PositionStatus(exit_reason.lower()) if exit_reason.lower() in [s.value for s in PositionStatus] else PositionStatus.CLOSED
        self.exit_time = timestamp
        self.exit_price = exit_price
        self.exit_reason = exit_reason
        
        # Final PnL calculation
        self.update_price(exit_price, timestamp)
    
    def is_open(self) -> bool:
        """Check if position is still open"""
        return self.status == PositionStatus.OPEN
    
    def get_summary(self) -> dict:
        """Get position summary"""
        return {
            'symbol': self.symbol,
            'mint': self.mint,
            'status': self.status.value,
            'entry_time': self.entry_time.isoformat(),
            'entry_price': self.entry_price,
            'entry_score': self.entry_score,
            'current_price': self.current_price,
            'exit_price': self.exit_price,
            'exit_reason': self.exit_reason,
            'pnl_usd': round(self.pnl_usd, 2),
            'pnl_pct': round(self.pnl_pct, 2),
            'max_profit_pct': round(self.max_profit_pct, 2),
            'max_drawdown_pct': round(self.max_drawdown_pct, 2),
            'hold_duration_min': round(self.hold_duration_min, 2),
            'position_size_usd': self.position_size_usd
        }

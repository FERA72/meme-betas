"""
SAFETY MODULE - Exit Logic

This module handles automatic exits to protect capital:
- Stop loss (price drops too much)
- Take profit (price reaches target)
- Rug detection (suspicious activity)
- Liquidity drain (LP being removed)
- No fills (no trading activity)
- Max hold time (position held too long)

CRITICAL for risk management!
"""

import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple
from enum import Enum


class ExitReason(Enum):
    """Exit reason codes."""
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    RUG_DETECTED = "rug_detected"
    LIQUIDITY_DRAIN = "liquidity_drain"
    NO_FILLS = "no_fills"
    MAX_HOLD_TIME = "max_hold_time"
    MANUAL = "manual"
    HONEYPOT = "honeypot"


class Position:
    """
    Represents an open trading position.
    """
    
    def __init__(
        self,
        mint: str,
        entry_price: float,
        entry_time: datetime,
        size_usd: float,
        size_tokens: float
    ):
        """
        Initialize position.
        
        Args:
            mint: Coin mint address
            entry_price: Entry price
            entry_time: When position was opened
            size_usd: Position size in USD
            size_tokens: Position size in tokens
        """
        self.mint = mint
        self.entry_price = entry_price
        self.entry_time = entry_time
        self.size_usd = size_usd
        self.size_tokens = size_tokens
        
        # Track peak price for trailing stop
        self.peak_price = entry_price
        self.peak_time = entry_time
    
    def update_peak(self, current_price: float, current_time: datetime):
        """Update peak price if new high."""
        if current_price > self.peak_price:
            self.peak_price = current_price
            self.peak_time = current_time
    
    def get_pnl(self, current_price: float) -> Tuple[float, float]:
        """
        Calculate current PnL.
        
        Args:
            current_price: Current price
            
        Returns:
            (pnl_usd, pnl_pct) tuple
        """
        current_value = self.size_tokens * current_price
        pnl_usd = current_value - self.size_usd
        pnl_pct = pnl_usd / self.size_usd if self.size_usd > 0 else 0.0
        
        return pnl_usd, pnl_pct
    
    def get_hold_time(self, current_time: datetime) -> int:
        """
        Get hold time in minutes.
        
        Args:
            current_time: Current time
            
        Returns:
            Hold time in minutes
        """
        return int((current_time - self.entry_time).total_seconds() / 60)


class SafetyManager:
    """
    Manages position safety and exit logic.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize safety manager.
        
        Args:
            config: Configuration dictionary with thresholds
        """
        # Load config from environment or use defaults
        self.stop_loss_pct = float(os.getenv('STOP_LOSS_PCT', 0.08))  # 8%
        self.take_profit_pct = float(os.getenv('TAKE_PROFIT_PCT', 0.20))  # 20%
        self.lp_drain_threshold = float(os.getenv('LP_DRAIN_THRESHOLD_PCT', 0.30))  # 30%
        self.max_hold_time_minutes = int(os.getenv('MAX_HOLD_TIME_MINUTES', 240))  # 4 hours
        self.no_fill_intervals = int(os.getenv('NO_FILL_INTERVALS', 10))  # 10 intervals
        
        # Override with config if provided
        if config:
            self.stop_loss_pct = config.get('stop_loss_pct', self.stop_loss_pct)
            self.take_profit_pct = config.get('take_profit_pct', self.take_profit_pct)
            self.lp_drain_threshold = config.get('lp_drain_threshold', self.lp_drain_threshold)
            self.max_hold_time_minutes = config.get('max_hold_time_minutes', self.max_hold_time_minutes)
            self.no_fill_intervals = config.get('no_fill_intervals', self.no_fill_intervals)
        
        print(f"🛡️  Safety Manager initialized")
        print(f"   Stop Loss: {self.stop_loss_pct*100:.1f}%")
        print(f"   Take Profit: {self.take_profit_pct*100:.1f}%")
        print(f"   LP Drain Threshold: {self.lp_drain_threshold*100:.1f}%")
        print(f"   Max Hold Time: {self.max_hold_time_minutes} minutes")
    
    def check_exit(
        self,
        position: Position,
        current_price: float,
        current_time: datetime,
        market_data: Dict[str, Any] = None
    ) -> Tuple[bool, Optional[ExitReason], str]:
        """
        Check if position should be exited.
        
        Args:
            position: Open position
            current_price: Current price
            current_time: Current time
            market_data: Current market data (liquidity, volume, etc.)
            
        Returns:
            (should_exit, exit_reason, message) tuple
        """
        # Calculate current PnL
        pnl_usd, pnl_pct = position.get_pnl(current_price)
        
        # Update peak price
        position.update_peak(current_price, current_time)
        
        # Check 1: Stop Loss
        if pnl_pct <= -self.stop_loss_pct:
            return (
                True,
                ExitReason.STOP_LOSS,
                f"Stop loss hit: {pnl_pct*100:.2f}% (threshold: {-self.stop_loss_pct*100:.1f}%)"
            )
        
        # Check 2: Take Profit
        if pnl_pct >= self.take_profit_pct:
            return (
                True,
                ExitReason.TAKE_PROFIT,
                f"Take profit hit: {pnl_pct*100:.2f}% (target: {self.take_profit_pct*100:.1f}%)"
            )
        
        # Check 3: Max Hold Time
        hold_time = position.get_hold_time(current_time)
        if hold_time >= self.max_hold_time_minutes:
            return (
                True,
                ExitReason.MAX_HOLD_TIME,
                f"Max hold time reached: {hold_time} minutes"
            )
        
        # Check 4: Market-based exits (if market data provided)
        if market_data:
            # Check liquidity drain
            if 'liquidity_change_pct' in market_data:
                liq_change = market_data['liquidity_change_pct']
                
                if liq_change <= -self.lp_drain_threshold:
                    return (
                        True,
                        ExitReason.LIQUIDITY_DRAIN,
                        f"Liquidity draining: {liq_change*100:.2f}%"
                    )
            
            # Check rug detection
            if market_data.get('is_rug', False):
                return (
                    True,
                    ExitReason.RUG_DETECTED,
                    "Rug pull detected by risk metrics"
                )
            
            # Check honeypot
            if market_data.get('is_honeypot', False):
                return (
                    True,
                    ExitReason.HONEYPOT,
                    "Honeypot detected - cannot sell"
                )
            
            # Check no trading activity
            if 'intervals_without_fills' in market_data:
                no_fill_count = market_data['intervals_without_fills']
                
                if no_fill_count >= self.no_fill_intervals:
                    return (
                        True,
                        ExitReason.NO_FILLS,
                        f"No trading activity for {no_fill_count} intervals"
                    )
        
        # No exit conditions met
        return (False, None, "")
    
    def calculate_position_size(
        self,
        bankroll: float,
        max_position_pct: float = None
    ) -> float:
        """
        Calculate safe position size.
        
        Args:
            bankroll: Current bankroll
            max_position_pct: Max % of bankroll per position
            
        Returns:
            Position size in USD
        """
        if max_position_pct is None:
            max_position_pct = float(os.getenv('MAX_POSITION_SIZE_PCT', 0.10))
        
        position_size = bankroll * max_position_pct
        
        return position_size
    
    def check_daily_loss_limit(
        self,
        daily_pnl: float,
        starting_bankroll: float,
        max_daily_loss_pct: float = None
    ) -> Tuple[bool, str]:
        """
        Check if daily loss limit exceeded.
        
        Args:
            daily_pnl: Total PnL today
            starting_bankroll: Starting bankroll for the day
            max_daily_loss_pct: Max daily loss percentage
            
        Returns:
            (limit_exceeded, message) tuple
        """
        if max_daily_loss_pct is None:
            max_daily_loss_pct = float(os.getenv('MAX_DAILY_LOSS_PCT', 0.15))
        
        loss_pct = daily_pnl / starting_bankroll if starting_bankroll > 0 else 0
        
        if loss_pct <= -max_daily_loss_pct:
            return (
                True,
                f"Daily loss limit exceeded: {loss_pct*100:.2f}% (limit: {-max_daily_loss_pct*100:.1f}%)"
            )
        
        return (False, "")


# ============================================
# EXAMPLE USAGE
# ============================================

if __name__ == "__main__":
    """
    Test safety manager.
    
    To run: python safety/exit_logic.py
    """
    
    print("Testing Safety Manager...")
    print("=" * 60)
    
    # Create safety manager
    safety = SafetyManager()
    
    # Create a test position
    print("\n1. Creating test position...")
    position = Position(
        mint="ABC123...",
        entry_price=0.0001000,
        entry_time=datetime.now() - timedelta(minutes=30),
        size_usd=500.0,
        size_tokens=5_000_000
    )
    
    print(f"   Entry: ${position.entry_price:.6f}")
    print(f"   Size: ${position.size_usd}")
    print(f"   Tokens: {position.size_tokens:,.0f}")
    
    # Test scenarios
    scenarios = [
        ("Normal price", 0.0001050, {}),
        ("Stop loss hit", 0.0000920, {}),
        ("Take profit hit", 0.0001210, {}),
        ("Liquidity drain", 0.0001100, {'liquidity_change_pct': -0.35}),
        ("Rug detected", 0.0001100, {'is_rug': True}),
        ("No fills", 0.0001050, {'intervals_without_fills': 12})
    ]
    
    for scenario_name, price, market_data in scenarios:
        print(f"\n2. Testing: {scenario_name}")
        print(f"   Current price: ${price:.6f}")
        
        should_exit, reason, message = safety.check_exit(
            position,
            price,
            datetime.now(),
            market_data
        )
        
        pnl_usd, pnl_pct = position.get_pnl(price)
        
        print(f"   PnL: ${pnl_usd:.2f} ({pnl_pct*100:+.2f}%)")
        print(f"   Exit? {should_exit}")
        
        if should_exit:
            print(f"   Reason: {reason.value}")
            print(f"   Message: {message}")
    
    # Test position sizing
    print("\n3. Testing position sizing...")
    bankroll = 10000
    position_size = safety.calculate_position_size(bankroll)
    
    print(f"   Bankroll: ${bankroll:,.0f}")
    print(f"   Position size: ${position_size:,.0f} (10%)")
    
    # Test daily loss limit
    print("\n4. Testing daily loss limit...")
    daily_pnl = -1600
    limit_exceeded, message = safety.check_daily_loss_limit(daily_pnl, bankroll)
    
    print(f"   Daily PnL: ${daily_pnl:,.0f}")
    print(f"   Limit exceeded? {limit_exceeded}")
    if limit_exceeded:
        print(f"   {message}")
    
    print("\n✅ Safety manager test complete!")

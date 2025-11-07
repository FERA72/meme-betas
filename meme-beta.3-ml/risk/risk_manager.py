# risk/risk_manager.py
"""
Risk Manager - Enforces risk limits and position sizing

Responsibilities:
- Validate trades against risk limits before execution
- Track current exposure across all positions
- Implement circuit breakers (max daily loss, max drawdown)
- Calculate position sizes with risk constraints
- Detect hazards (rugs, liquidity issues, volatility spikes)
- Enforce cooldowns and rate limits

This is the GUARDIAN - it says NO when things are risky!
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


@dataclass
class Position:
    """Represents an open position"""
    mint: str
    entry_time: datetime
    entry_price: float
    size_usd: float
    strategy_id: str
    stop_loss_pct: float
    take_profit_pct: float


@dataclass
class RiskLimits:
    """Risk limits from strategy spec"""
    max_position_size: float  # Max % of bankroll per trade
    max_concurrent_positions: int
    max_daily_loss: float  # Max % loss per day
    max_drawdown: float  # Max % drawdown from peak
    max_position_exposure: float  # Max % of bankroll at risk
    min_reward_risk_ratio: float
    max_slippage_pct: float
    min_liquidity_usd: float
    max_impact_pct: float


@dataclass
class TradeDecision:
    """Result of risk check"""
    allowed: bool
    reason: str
    adjusted_size: Optional[float] = None  # If size needs adjustment


class RiskManager:
    """
    Manages risk across all trading activity.
    
    Tracks:
    - Open positions
    - Daily PnL
    - Peak bankroll (for drawdown calc)
    - Recent trades (for cooldowns)
    - Circuit breaker state
    
    Usage:
        risk_mgr = RiskManager(bankroll=10000)
        
        # Before entering a trade
        decision = risk_mgr.check_entry(
            mint="ABC...",
            size=500,
            risk_limits=limits,
            current_price=1.0,
            liquidity=15000
        )
        
        if decision.allowed:
            # Execute trade
            risk_mgr.open_position(position)
        
        # Before exiting
        decision = risk_mgr.check_exit(position_id)
        if decision.allowed:
            # Execute exit
            risk_mgr.close_position(position_id, pnl=50)
    """
    
    def __init__(self, bankroll: float, start_date: datetime = None):
        """
        Initialize risk manager.
        
        Args:
            bankroll: Starting bankroll in USD
            start_date: Start date (default: now)
        """
        self.initial_bankroll = bankroll
        self.current_bankroll = bankroll
        self.peak_bankroll = bankroll
        
        # Track positions
        self.open_positions: Dict[str, Position] = {}  # position_id -> Position
        
        # Track daily stats
        self.daily_start_date = start_date or datetime.now()
        self.daily_start_bankroll = bankroll
        self.daily_pnl = 0.0
        self.daily_trade_count = 0
        
        # Trade history (for cooldowns)
        self.recent_trades: List[Dict] = []  # Last N trades
        
        # Cooldowns
        self.mint_cooldowns: Dict[str, datetime] = {}  # mint -> last trade time
        self.last_trade_time: Optional[datetime] = None
        self.last_loss_time: Optional[datetime] = None
        self.last_stop_loss_time: Optional[datetime] = None
        
        # Circuit breaker
        self.circuit_breaker_active = False
        self.circuit_breaker_reason = ""
        
        # Rug detection signals
        self.rug_signals: Dict[str, bool] = {}  # mint -> is_rug
        
        logger.info(f"RiskManager initialized with bankroll: ${bankroll:,.2f}")
    
    # ========================================================================
    # ENTRY CHECKS
    # ========================================================================
    
    def check_entry(
        self,
        mint: str,
        size: float,
        risk_limits: RiskLimits,
        current_price: float,
        liquidity: float,
        strategy_id: str = "",
        current_time: datetime = None
    ) -> TradeDecision:
        """
        Check if entry trade is allowed under risk limits.
        
        Args:
            mint: Mint address
            size: Proposed position size in USD
            risk_limits: Risk limits from strategy
            current_price: Current market price
            liquidity: Current liquidity in USD
            strategy_id: Strategy ID
            current_time: Current timestamp (default: now)
            
        Returns:
            TradeDecision with allowed/rejected + reason
        """
        if current_time is None:
            current_time = datetime.now()
        
        # Check 1: Circuit breaker
        if self.circuit_breaker_active:
            return TradeDecision(
                allowed=False,
                reason=f"Circuit breaker active: {self.circuit_breaker_reason}"
            )
        
        # Check 2: Rug detection
        if self.rug_signals.get(mint, False):
            return TradeDecision(
                allowed=False,
                reason=f"Rug signals detected for {mint}"
            )
        
        # Check 3: Max concurrent positions
        if len(self.open_positions) >= risk_limits.max_concurrent_positions:
            return TradeDecision(
                allowed=False,
                reason=f"Max concurrent positions ({risk_limits.max_concurrent_positions}) reached"
            )
        
        # Check 4: Position size limits
        size_pct = size / self.current_bankroll
        if size_pct > risk_limits.max_position_size:
            # Try to adjust size down
            adjusted_size = self.current_bankroll * risk_limits.max_position_size
            return TradeDecision(
                allowed=True,
                reason=f"Position size adjusted from ${size:.2f} to ${adjusted_size:.2f}",
                adjusted_size=adjusted_size
            )
        
        # Check 5: Total exposure
        current_exposure = self._calculate_total_exposure()
        new_exposure = current_exposure + size
        exposure_pct = new_exposure / self.current_bankroll
        
        if exposure_pct > risk_limits.max_position_exposure:
            return TradeDecision(
                allowed=False,
                reason=f"Total exposure ({exposure_pct:.1%}) exceeds limit ({risk_limits.max_position_exposure:.1%})"
            )
        
        # Check 6: Daily loss limit
        daily_loss_pct = abs(self.daily_pnl) / self.daily_start_bankroll
        if self.daily_pnl < 0 and daily_loss_pct >= risk_limits.max_daily_loss:
            self._activate_circuit_breaker(f"Daily loss limit reached: {daily_loss_pct:.1%}")
            return TradeDecision(
                allowed=False,
                reason=f"Daily loss limit reached: {daily_loss_pct:.1%}"
            )
        
        # Check 7: Drawdown limit
        drawdown_pct = (self.peak_bankroll - self.current_bankroll) / self.peak_bankroll
        if drawdown_pct >= risk_limits.max_drawdown:
            self._activate_circuit_breaker(f"Max drawdown reached: {drawdown_pct:.1%}")
            return TradeDecision(
                allowed=False,
                reason=f"Max drawdown ({drawdown_pct:.1%}) reached"
            )
        
        # Check 8: Liquidity minimum
        if liquidity < risk_limits.min_liquidity_usd:
            return TradeDecision(
                allowed=False,
                reason=f"Insufficient liquidity: ${liquidity:.0f} < ${risk_limits.min_liquidity_usd:.0f}"
            )
        
        # Check 9: Price impact
        price_impact_pct = (size / liquidity) * 100
        if price_impact_pct > risk_limits.max_impact_pct:
            return TradeDecision(
                allowed=False,
                reason=f"Price impact too high: {price_impact_pct:.2f}% > {risk_limits.max_impact_pct:.2f}%"
            )
        
        # Check 10: Cooldowns
        cooldown_check = self._check_cooldowns(mint, current_time)
        if not cooldown_check.allowed:
            return cooldown_check
        
        # All checks passed!
        return TradeDecision(
            allowed=True,
            reason="All risk checks passed"
        )
    
    # ========================================================================
    # EXIT CHECKS
    # ========================================================================
    
    def check_exit(
        self,
        position_id: str,
        current_price: float,
        liquidity: float,
        reason: str = ""
    ) -> TradeDecision:
        """
        Check if exit trade is allowed.
        
        Args:
            position_id: ID of position to exit
            current_price: Current market price
            liquidity: Current liquidity
            reason: Exit reason
            
        Returns:
            TradeDecision
        """
        if position_id not in self.open_positions:
            return TradeDecision(
                allowed=False,
                reason=f"Position {position_id} not found"
            )
        
        position = self.open_positions[position_id]
        
        # Calculate unrealized PnL
        pnl_pct = (current_price - position.entry_price) / position.entry_price * 100
        
        # Check stop loss hit
        if pnl_pct <= -position.stop_loss_pct:
            logger.warning(f"Stop loss hit for {position_id}: {pnl_pct:.2f}%")
            return TradeDecision(allowed=True, reason=f"Stop loss: {pnl_pct:.2f}%")
        
        # Check take profit hit
        if pnl_pct >= position.take_profit_pct:
            logger.info(f"Take profit hit for {position_id}: {pnl_pct:.2f}%")
            return TradeDecision(allowed=True, reason=f"Take profit: {pnl_pct:.2f}%")
        
        # Check rug signals
        if self.rug_signals.get(position.mint, False):
            logger.warning(f"Rug detected for {position_id}, forcing exit")
            return TradeDecision(allowed=True, reason="Rug detection - emergency exit")
        
        # Allow exit
        return TradeDecision(allowed=True, reason=reason or "Normal exit")
    
    # ========================================================================
    # POSITION TRACKING
    # ========================================================================
    
    def open_position(self, position: Position) -> str:
        """
        Open a new position.
        
        Args:
            position: Position object
            
        Returns:
            position_id
        """
        # Generate unique position ID
        position_id = f"{position.mint}_{position.entry_time.strftime('%Y%m%d_%H%M%S')}"
        
        self.open_positions[position_id] = position
        
        logger.info(f"Opened position {position_id}: {position.mint} @ ${position.entry_price:.6f} (${position.size_usd:.2f})")
        
        return position_id
    
    def close_position(
        self,
        position_id: str,
        exit_price: float,
        pnl_usd: float,
        current_time: datetime = None
    ):
        """
        Close a position.
        
        Args:
            position_id: Position to close
            exit_price: Exit price
            pnl_usd: Profit/loss in USD
            current_time: Exit timestamp (default: now)
        """
        if position_id not in self.open_positions:
            logger.error(f"Cannot close position {position_id}: not found")
            return
        
        position = self.open_positions[position_id]
        
        # Update bankroll
        self.current_bankroll += pnl_usd
        self.daily_pnl += pnl_usd
        
        # Update peak
        if self.current_bankroll > self.peak_bankroll:
            self.peak_bankroll = self.current_bankroll
        
        # Record trade
        if current_time is None:
            current_time = datetime.now()
            
        trade_record = {
            'position_id': position_id,
            'mint': position.mint,
            'entry_time': position.entry_time,
            'exit_time': current_time,
            'entry_price': position.entry_price,
            'exit_price': exit_price,
            'size_usd': position.size_usd,
            'pnl_usd': pnl_usd,
            'pnl_pct': (pnl_usd / position.size_usd) * 100,
            'hold_time_minutes': (current_time - position.entry_time).total_seconds() / 60
        }
        
        self.recent_trades.append(trade_record)
        
        # Keep only last 100 trades
        if len(self.recent_trades) > 100:
            self.recent_trades = self.recent_trades[-100:]
        
        # Update cooldowns
        self.last_trade_time = current_time
        self.mint_cooldowns[position.mint] = current_time
        
        if pnl_usd < 0:
            self.last_loss_time = current_time
            
            # Check if stop loss was hit
            pnl_pct = (exit_price - position.entry_price) / position.entry_price * 100
            if pnl_pct <= -position.stop_loss_pct:
                self.last_stop_loss_time = current_time
        
        # Remove from open positions
        del self.open_positions[position_id]
        
        self.daily_trade_count += 1
        
        logger.info(f"Closed position {position_id}: PnL ${pnl_usd:.2f} ({trade_record['pnl_pct']:.2f}%)")
        logger.info(f"Current bankroll: ${self.current_bankroll:.2f}")
    
    # ========================================================================
    # COOLDOWNS
    # ========================================================================
    
    def _check_cooldowns(self, mint: str, current_time: datetime) -> TradeDecision:
        """Check if cooldown periods have elapsed"""
        
        # Check: minimum time between any trades
        if self.last_trade_time:
            time_since_last = (current_time - self.last_trade_time).total_seconds()
            # Note: cooldown times should come from strategy, hardcoded here for now
            if time_since_last < 60:  # 60 seconds
                return TradeDecision(
                    allowed=False,
                    reason=f"Cooldown: {60 - time_since_last:.0f}s until next trade"
                )
        
        # Check: per-mint cooldown
        if mint in self.mint_cooldowns:
            time_since_mint = (current_time - self.mint_cooldowns[mint]).total_seconds()
            mint_cooldown = 180  # 3 minutes
            if time_since_mint < mint_cooldown:
                return TradeDecision(
                    allowed=False,
                    reason=f"Mint cooldown: {mint_cooldown - time_since_mint:.0f}s for {mint}"
                )
        
        # Check: after-loss cooldown
        if self.last_loss_time:
            time_since_loss = (current_time - self.last_loss_time).total_seconds()
            loss_cooldown = 120  # 2 minutes
            if time_since_loss < loss_cooldown:
                return TradeDecision(
                    allowed=False,
                    reason=f"After-loss cooldown: {loss_cooldown - time_since_loss:.0f}s"
                )
        
        # Check: after-stop-loss cooldown
        if self.last_stop_loss_time:
            time_since_sl = (current_time - self.last_stop_loss_time).total_seconds()
            sl_cooldown = 300  # 5 minutes
            if time_since_sl < sl_cooldown:
                return TradeDecision(
                    allowed=False,
                    reason=f"After-stop-loss cooldown: {sl_cooldown - time_since_sl:.0f}s"
                )
        
        return TradeDecision(allowed=True, reason="Cooldowns clear")
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    def _calculate_total_exposure(self) -> float:
        """Calculate total USD exposure across all open positions"""
        return sum(pos.size_usd for pos in self.open_positions.values())
    
    def _activate_circuit_breaker(self, reason: str):
        """Activate circuit breaker to halt all trading"""
        self.circuit_breaker_active = True
        self.circuit_breaker_reason = reason
        logger.error(f"🚨 CIRCUIT BREAKER ACTIVATED: {reason}")
    
    def reset_circuit_breaker(self):
        """Manually reset circuit breaker"""
        self.circuit_breaker_active = False
        self.circuit_breaker_reason = ""
        logger.info("Circuit breaker reset")
    
    def reset_daily_stats(self, current_time: datetime = None):
        """Reset daily statistics (call at start of new trading day)"""
        if current_time is None:
            current_time = datetime.now()
            
        self.daily_start_date = current_time
        self.daily_start_bankroll = self.current_bankroll
        self.daily_pnl = 0.0
        self.daily_trade_count = 0
        
        logger.info(f"Daily stats reset. New day starting bankroll: ${self.current_bankroll:.2f}")
    
    def mark_rug(self, mint: str, is_rug: bool = True):
        """Mark a mint as rug/scam"""
        self.rug_signals[mint] = is_rug
        if is_rug:
            logger.warning(f"🚩 Marked {mint} as RUG")
    
    def get_stats(self) -> Dict:
        """Get current risk statistics"""
        total_exposure = self._calculate_total_exposure()
        exposure_pct = (total_exposure / self.current_bankroll) * 100 if self.current_bankroll > 0 else 0
        drawdown_pct = ((self.peak_bankroll - self.current_bankroll) / self.peak_bankroll) * 100
        daily_pnl_pct = (self.daily_pnl / self.daily_start_bankroll) * 100 if self.daily_start_bankroll > 0 else 0
        
        return {
            'bankroll': self.current_bankroll,
            'peak_bankroll': self.peak_bankroll,
            'drawdown_pct': drawdown_pct,
            'open_positions': len(self.open_positions),
            'total_exposure': total_exposure,
            'exposure_pct': exposure_pct,
            'daily_pnl': self.daily_pnl,
            'daily_pnl_pct': daily_pnl_pct,
            'daily_trades': self.daily_trade_count,
            'circuit_breaker': self.circuit_breaker_active,
            'total_pnl': self.current_bankroll - self.initial_bankroll,
            'total_pnl_pct': ((self.current_bankroll - self.initial_bankroll) / self.initial_bankroll) * 100
        }


if __name__ == '__main__':
    # Test risk manager
    logging.basicConfig(level=logging.INFO)
    
    print("\n" + "="*60)
    print("Risk Manager Test")
    print("="*60 + "\n")
    
    # Initialize
    risk_mgr = RiskManager(bankroll=10000)
    
    # Create risk limits
    limits = RiskLimits(
        max_position_size=0.10,
        max_concurrent_positions=3,
        max_daily_loss=0.15,
        max_drawdown=0.25,
        max_position_exposure=0.30,
        min_reward_risk_ratio=2.0,
        max_slippage_pct=2.0,
        min_liquidity_usd=5000,
        max_impact_pct=3.0
    )
    
    # Test entry
    print("Test 1: Normal entry")
    decision = risk_mgr.check_entry(
        mint="ABC123",
        size=800,
        risk_limits=limits,
        current_price=1.0,
        liquidity=15000
    )
    print(f"  Result: {decision.allowed} - {decision.reason}")
    
    # Test position size too large
    print("\nTest 2: Position size too large")
    decision = risk_mgr.check_entry(
        mint="ABC123",
        size=1500,
        risk_limits=limits,
        current_price=1.0,
        liquidity=15000
    )
    print(f"  Result: {decision.allowed} - {decision.reason}")
    if decision.adjusted_size:
        print(f"  Adjusted size: ${decision.adjusted_size:.2f}")
    
    # Test insufficient liquidity
    print("\nTest 3: Insufficient liquidity")
    decision = risk_mgr.check_entry(
        mint="ABC123",
        size=800,
        risk_limits=limits,
        current_price=1.0,
        liquidity=3000  # Below minimum
    )
    print(f"  Result: {decision.allowed} - {decision.reason}")
    
    print("\n✓ Risk manager tests complete")
    print(f"\nCurrent stats:")
    stats = risk_mgr.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")

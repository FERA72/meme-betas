# sim_engine/sim_engine.py
"""
Simulation Engine - Live/Paper trading simulator

Responsibilities:
- Connect to live candle feed for a specific mint
- Make autonomous trading decisions in real-time
- Execute paper trades with simulated fills
- Track live PnL and positions
- Send updates to Discord
- Persist state to database
- Support start/stop/resume controls

This is the "live" component that Beta.2 calls when you click a Discord button.
"""

import asyncio
import json
from typing import Dict, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import logging
import threading
import time

# Import our modules
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strategy_compiler.compiler import Policy, MarketContext
from feature_store.feature_store import FeatureStore
from risk.risk_manager import RiskManager, Position, RiskLimits
from db.schemas import get_connection

logger = logging.getLogger(__name__)


@dataclass
class SimConfig:
    """Configuration for simulation"""
    run_id: str
    mint: str
    strategy_id: str
    initial_bankroll: float
    mode: str = 'paper'  # 'paper' or 'live_sim'
    # Live feed settings
    candle_interval_seconds: int = 60  # 1-minute candles
    # State persistence
    save_state_interval_seconds: int = 30  # Save every 30 seconds
    # Discord webhook (optional)
    discord_webhook_url: Optional[str] = None


@dataclass
class SimState:
    """Current state of simulation"""
    run_id: str
    mint: str
    status: str  # 'running', 'paused', 'stopped'
    started_at: datetime
    current_bankroll: float
    open_positions: int
    total_trades: int
    total_pnl: float
    last_update: datetime


class SimEngine:
    """
    Live trading simulation engine.
    
    Usage:
        # Initialize
        sim = SimEngine(policy, config)
        
        # Start simulation (non-blocking)
        sim.start()
        
        # Check status
        state = sim.get_state()
        
        # Pause/Resume
        sim.pause()
        sim.resume()
        
        # Stop
        sim.stop()
    """
    
    def __init__(
        self,
        policy: Policy,
        config: SimConfig,
        candle_feed_fn: Optional[Callable] = None
    ):
        """
        Initialize simulation engine.
        
        Args:
            policy: Compiled strategy policy
            config: Simulation configuration
            candle_feed_fn: Function to get live candles (mint, start_time) -> candle_dict
                           If None, will use dummy data for testing
        """
        self.policy = policy
        self.config = config
        self.candle_feed_fn = candle_feed_fn or self._dummy_candle_feed
        
        # Components
        self.feature_store = FeatureStore()
        self.risk_mgr = RiskManager(
            bankroll=config.initial_bankroll,
            start_date=datetime.now()
        )
        
        # State
        self.status = 'initialized'  # 'initialized', 'running', 'paused', 'stopped'
        self.started_at = None
        self.paused_at = None
        
        # Live data buffer
        self.candle_buffer = []  # Recent candles (for feature computation)
        self.max_buffer_size = 200  # Keep last 200 candles
        
        # Open positions
        self.open_positions = {}  # position_id -> dict
        
        # Trade history
        self.trades = []
        
        # Background thread
        self.sim_thread = None
        self.stop_event = threading.Event()
        
        # Callbacks
        self.on_trade_callback = None  # Called when trade executes
        self.on_update_callback = None  # Called periodically
        
        logger.info(f"SimEngine initialized: {config.run_id} for {config.mint}")
    
    # ========================================================================
    # CONTROL METHODS
    # ========================================================================
    
    def start(self):
        """Start the simulation (non-blocking)"""
        if self.status == 'running':
            logger.warning("Simulation already running")
            return
        
        self.status = 'running'
        self.started_at = datetime.now()
        self.stop_event.clear()
        
        # Start background thread
        self.sim_thread = threading.Thread(target=self._run_loop, daemon=True)
        self.sim_thread.start()
        
        logger.info(f"🚀 Simulation started: {self.config.run_id}")
        
        # Save initial state to DB
        self._save_state_to_db()
    
    def pause(self):
        """Pause the simulation"""
        if self.status != 'running':
            logger.warning("Simulation not running")
            return
        
        self.status = 'paused'
        self.paused_at = datetime.now()
        
        logger.info(f"⏸️  Simulation paused: {self.config.run_id}")
        
        self._save_state_to_db()
    
    def resume(self):
        """Resume the simulation"""
        if self.status != 'paused':
            logger.warning("Simulation not paused")
            return
        
        self.status = 'running'
        self.paused_at = None
        
        logger.info(f"▶️  Simulation resumed: {self.config.run_id}")
    
    def stop(self):
        """Stop the simulation"""
        if self.status == 'stopped':
            logger.warning("Simulation already stopped")
            return
        
        self.status = 'stopped'
        self.stop_event.set()
        
        # Close all positions
        self._close_all_positions()
        
        # Wait for thread to finish
        if self.sim_thread and self.sim_thread.is_alive():
            self.sim_thread.join(timeout=5)
        
        # Save final state
        self._save_state_to_db()
        
        logger.info(f"⏹️  Simulation stopped: {self.config.run_id}")
        logger.info(f"Final bankroll: ${self.risk_mgr.current_bankroll:,.2f}")
        logger.info(f"Total PnL: ${self._get_total_pnl():,.2f}")
    
    # ========================================================================
    # MAIN SIMULATION LOOP
    # ========================================================================
    
    def _run_loop(self):
        """
        Main simulation loop (runs in background thread).
        
        This loop:
        1. Fetches latest candle
        2. Updates feature store
        3. Checks exits (if in position)
        4. Checks entries (if not at limit)
        5. Saves state periodically
        6. Sends Discord updates
        """
        logger.info("Simulation loop started")
        
        last_save_time = datetime.now()
        last_candle_time = datetime.now()
        
        while not self.stop_event.is_set():
            try:
                # Check if paused
                if self.status == 'paused':
                    time.sleep(1)
                    continue
                
                # Get latest candle (poll every second)
                current_time = datetime.now()
                time_since_last_candle = (current_time - last_candle_time).total_seconds()
                
                if time_since_last_candle >= self.config.candle_interval_seconds:
                    # Fetch new candle
                    candle = self.candle_feed_fn(self.config.mint, current_time)
                    
                    if candle:
                        self._process_candle(candle)
                        last_candle_time = current_time
                
                # Save state periodically
                time_since_save = (current_time - last_save_time).total_seconds()
                if time_since_save >= self.config.save_state_interval_seconds:
                    self._save_state_to_db()
                    last_save_time = current_time
                    
                    # Send Discord update
                    self._send_discord_update()
                
                # Sleep briefly
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"Error in simulation loop: {e}", exc_info=True)
                time.sleep(5)  # Wait before retrying
        
        logger.info("Simulation loop ended")
    
    def _process_candle(self, candle: Dict):
        """
        Process a new candle.
        
        Args:
            candle: Dict with keys: timestamp, open, high, low, close, volume, etc.
        """
        # Add to buffer
        self.candle_buffer.append(candle)
        
        # Trim buffer if too large
        if len(self.candle_buffer) > self.max_buffer_size:
            self.candle_buffer = self.candle_buffer[-self.max_buffer_size:]
        
        # Update feature store (need enough candles for features)
        if len(self.candle_buffer) >= 60:  # Need at least 60 for indicators
            import pandas as pd
            candles_df = pd.DataFrame(self.candle_buffer)
            self.feature_store.load_candles(candles_df)
            self.feature_store.compute_all_features()
        else:
            # Not enough data yet
            logger.debug(f"Buffering candles: {len(self.candle_buffer)}/60")
            return
        
        # Build market context
        ctx = self._build_context(candle)
        
        # Check exits first
        self._check_exits(ctx)
        
        # Check entries
        if len(self.open_positions) < self.policy.risk['max_concurrent_positions']:
            self._check_entries(ctx)
    
    def _build_context(self, candle: Dict) -> MarketContext:
        """Build MarketContext from current candle"""
        # Get features for this timestamp
        features = self.feature_store.get_features_at_time(candle['timestamp'])
        
        # Check if we're in a position
        in_position = len(self.open_positions) > 0
        entry_price = None
        position_size_usd = None
        unrealized_pnl_pct = None
        hold_time_minutes = None
        
        if in_position:
            # Get first position (simplification)
            pos_id = list(self.open_positions.keys())[0]
            pos_info = self.open_positions[pos_id]
            entry_price = pos_info['entry_price']
            position_size_usd = pos_info['size_usd']
            unrealized_pnl_pct = ((candle['close'] - entry_price) / entry_price) * 100
            hold_time_minutes = (candle['timestamp'] - pos_info['entry_time']).total_seconds() / 60
        
        ctx = MarketContext(
            price_close=candle['close'],
            price_open=candle['open'],
            price_high=candle['high'],
            price_low=candle['low'],
            volume_total=candle['volume'],
            volume_buy=candle.get('buy_volume', candle['volume'] * 0.5),
            volume_sell=candle.get('sell_volume', candle['volume'] * 0.5),
            liquidity_usd=candle.get('liquidity_usd', 10000),
            liquidity_fdv=candle.get('fdv', 100000),
            liquidity_age_min=candle.get('liquidity_age_min', 60),
            indicators=features['indicators'],
            features=features['features'],
            in_position=in_position,
            entry_price=entry_price,
            position_size_usd=position_size_usd,
            unrealized_pnl_pct=unrealized_pnl_pct,
            hold_time_minutes=hold_time_minutes,
            rug_signals_detected=False,  # TODO: Implement rug detection
            circuit_breaker_active=self.risk_mgr.circuit_breaker_active,
            mint=self.config.mint,
            timestamp=candle['timestamp']
        )
        
        return ctx
    
    def _check_entries(self, ctx: MarketContext):
        """Check if we should enter a position"""
        # Ask policy
        should_enter, confidence, reason = self.policy.should_enter(ctx)
        
        if not should_enter:
            return
        
        # Calculate position size
        size_usd = self.policy.size(ctx, confidence, self.risk_mgr.current_bankroll)
        
        # Get risk limits
        risk_caps = self.policy.risk_caps(ctx)
        risk_limits = RiskLimits(
            max_position_size=risk_caps.max_position_size,
            max_concurrent_positions=self.policy.risk['max_concurrent_positions'],
            max_daily_loss=self.policy.risk['max_daily_loss'],
            max_drawdown=self.policy.risk['max_drawdown'],
            max_position_exposure=self.policy.risk['max_position_exposure'],
            min_reward_risk_ratio=self.policy.risk.get('min_reward_risk_ratio', 2.0),
            max_slippage_pct=self.policy.risk.get('max_slippage_pct', 2.0),
            min_liquidity_usd=self.policy.risk.get('min_liquidity_usd', 5000),
            max_impact_pct=self.policy.risk.get('max_impact_pct', 3.0)
        )
        
        # Check with risk manager
        decision = self.risk_mgr.check_entry(
            mint=self.config.mint,
            size=size_usd,
            risk_limits=risk_limits,
            current_price=ctx.price_close,
            liquidity=ctx.liquidity_usd,
            strategy_id=self.config.strategy_id,
            current_time=ctx.timestamp
        )
        
        if not decision.allowed:
            logger.debug(f"Entry rejected: {decision.reason}")
            return
        
        # Adjust size if needed
        if decision.adjusted_size:
            size_usd = decision.adjusted_size
        
        # Execute entry (paper trade)
        entry_price = ctx.price_close  # Simplified - assume instant fill at market
        
        # Create position
        position = Position(
            mint=self.config.mint,
            entry_time=ctx.timestamp,
            entry_price=entry_price,
            size_usd=size_usd,
            strategy_id=self.config.strategy_id,
            stop_loss_pct=risk_caps.stop_loss_pct,
            take_profit_pct=risk_caps.take_profit_pct
        )
        
        position_id = self.risk_mgr.open_position(position)
        
        # Track position
        self.open_positions[position_id] = {
            'position': position,
            'entry_price': entry_price,
            'size_usd': size_usd,
            'entry_time': ctx.timestamp,
            'confidence': confidence,
            'reason': reason
        }
        
        logger.info(f"📈 ENTRY: ${entry_price:.6f} | Size: ${size_usd:.2f} | {reason}")
        
        # Save trade to DB
        self._save_trade_to_db('buy', position_id, entry_price, size_usd, reason)
        
        # Callback
        if self.on_trade_callback:
            self.on_trade_callback('entry', position_id, entry_price, size_usd, reason)
    
    def _check_exits(self, ctx: MarketContext):
        """Check if we should exit any positions"""
        if not self.open_positions:
            return
        
        for position_id in list(self.open_positions.keys()):
            pos_info = self.open_positions[position_id]
            
            # Ask policy
            should_exit, reason = self.policy.should_exit(ctx)
            
            if not should_exit:
                continue
            
            # Execute exit (paper trade)
            exit_price = ctx.price_close
            
            # Calculate PnL
            pnl_usd = (exit_price - pos_info['entry_price']) / pos_info['entry_price'] * pos_info['size_usd']
            pnl_pct = ((exit_price - pos_info['entry_price']) / pos_info['entry_price']) * 100
            
            # Close with risk manager
            self.risk_mgr.close_position(
                position_id=position_id,
                exit_price=exit_price,
                pnl_usd=pnl_usd,
                current_time=ctx.timestamp
            )
            
            # Record trade
            trade = {
                'position_id': position_id,
                'mint': self.config.mint,
                'entry_time': pos_info['entry_time'],
                'exit_time': ctx.timestamp,
                'entry_price': pos_info['entry_price'],
                'exit_price': exit_price,
                'size_usd': pos_info['size_usd'],
                'pnl_usd': pnl_usd,
                'pnl_pct': pnl_pct,
                'hold_time_minutes': (ctx.timestamp - pos_info['entry_time']).total_seconds() / 60,
                'entry_reason': pos_info['reason'],
                'exit_reason': reason
            }
            
            self.trades.append(trade)
            
            # Remove from open positions
            del self.open_positions[position_id]
            
            logger.info(f"📉 EXIT: ${exit_price:.6f} | PnL: ${pnl_usd:.2f} ({pnl_pct:.2f}%) | {reason}")
            
            # Save trade to DB
            self._save_trade_to_db('sell', position_id, exit_price, pos_info['size_usd'], reason, pnl_usd, pnl_pct)
            
            # Callback
            if self.on_trade_callback:
                self.on_trade_callback('exit', position_id, exit_price, pnl_usd, reason)
    
    def _close_all_positions(self):
        """Close all open positions (emergency or end of sim)"""
        if not self.open_positions:
            return
        
        logger.info(f"Closing {len(self.open_positions)} positions...")
        
        # Get last known price (from buffer)
        if self.candle_buffer:
            last_candle = self.candle_buffer[-1]
            exit_price = last_candle['close']
            exit_time = last_candle['timestamp']
        else:
            logger.warning("No candles in buffer, cannot close positions")
            return
        
        for position_id in list(self.open_positions.keys()):
            pos_info = self.open_positions[position_id]
            pnl_usd = (exit_price - pos_info['entry_price']) / pos_info['entry_price'] * pos_info['size_usd']
            
            self.risk_mgr.close_position(
                position_id=position_id,
                exit_price=exit_price,
                pnl_usd=pnl_usd,
                current_time=exit_time
            )
            
            self._save_trade_to_db('sell', position_id, exit_price, pos_info['size_usd'], 'Sim stopped', pnl_usd)
            
            del self.open_positions[position_id]
    
    # ========================================================================
    # STATE MANAGEMENT
    # ========================================================================
    
    def get_state(self) -> SimState:
        """Get current simulation state"""
        return SimState(
            run_id=self.config.run_id,
            mint=self.config.mint,
            status=self.status,
            started_at=self.started_at or datetime.now(),
            current_bankroll=self.risk_mgr.current_bankroll,
            open_positions=len(self.open_positions),
            total_trades=len(self.trades),
            total_pnl=self._get_total_pnl(),
            last_update=datetime.now()
        )
    
    def _get_total_pnl(self) -> float:
        """Calculate total PnL"""
        return self.risk_mgr.current_bankroll - self.config.initial_bankroll
    
    def _save_state_to_db(self):
        """Save current state to database"""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            
            state = self.get_state()
            stats = self.risk_mgr.get_stats()
            
            # Upsert run record
            cursor.execute("""
                INSERT INTO runs (
                    id, mint, mode, started_at, status,
                    bankroll_start, bankroll_end, total_pnl, total_pnl_pct,
                    num_trades, strategy_id, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (id) DO UPDATE SET
                    status = EXCLUDED.status,
                    bankroll_end = EXCLUDED.bankroll_end,
                    total_pnl = EXCLUDED.total_pnl,
                    total_pnl_pct = EXCLUDED.total_pnl_pct,
                    num_trades = EXCLUDED.num_trades,
                    updated_at = NOW()
            """, (
                self.config.run_id,
                self.config.mint,
                self.config.mode,
                self.started_at,
                self.status,
                self.config.initial_bankroll,
                self.risk_mgr.current_bankroll,
                stats['total_pnl'],
                stats['total_pnl_pct'],
                len(self.trades),
                self.config.strategy_id
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            
        except Exception as e:
            logger.error(f"Failed to save state to DB: {e}")
    
    def _save_trade_to_db(
        self,
        side: str,
        position_id: str,
        price: float,
        size_usd: float,
        reason: str,
        pnl_usd: float = None,
        pnl_pct: float = None
    ):
        """Save trade to database"""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO trades (
                    run_id, mint, timestamp, side, quantity, price, value_usd,
                    pnl_usd, pnl_pct, reason_json, strategy_id, position_id
                )
                VALUES (%s, %s, NOW(), %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                self.config.run_id,
                self.config.mint,
                side,
                size_usd / price,  # quantity
                price,
                size_usd,
                pnl_usd,
                pnl_pct,
                json.dumps({'reason': reason}),
                self.config.strategy_id,
                position_id
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            
        except Exception as e:
            logger.error(f"Failed to save trade to DB: {e}")
    
    # ========================================================================
    # DISCORD INTEGRATION
    # ========================================================================
    
    def _send_discord_update(self):
        """Send update to Discord webhook"""
        if not self.config.discord_webhook_url:
            return
        
        state = self.get_state()
        stats = self.risk_mgr.get_stats()
        
        # Build message
        message = {
            'content': f"**{self.config.run_id}** | {self.config.mint[:8]}...\n"
                      f"💰 Bankroll: ${stats['bankroll']:,.2f}\n"
                      f"📊 PnL: ${stats['total_pnl']:,.2f} ({stats['total_pnl_pct']:.2f}%)\n"
                      f"📈 Positions: {stats['open_positions']}\n"
                      f"🎯 Trades: {state.total_trades}\n"
                      f"⚠️ Exposure: {stats['exposure_pct']:.1f}%"
        }
        
        # Send to webhook (simplified - you'd use requests library)
        # import requests
        # requests.post(self.config.discord_webhook_url, json=message)
        
        logger.debug(f"Discord update: {message['content']}")
    
    # ========================================================================
    # DUMMY DATA (FOR TESTING)
    # ========================================================================
    
    def _dummy_candle_feed(self, mint: str, timestamp: datetime) -> Dict:
        """
        Generate dummy candle data for testing.
        
        In production, this would query DexScreener/Raydium/etc.
        """
        # Generate random-walk price
        if not hasattr(self, '_last_price'):
            self._last_price = 1.0
        
        change = np.random.normal(0, 0.02)  # 2% volatility
        self._last_price *= (1 + change)
        
        candle = {
            'timestamp': timestamp,
            'open': self._last_price * (1 + np.random.uniform(-0.01, 0.01)),
            'high': self._last_price * (1 + abs(np.random.uniform(0, 0.02))),
            'low': self._last_price * (1 - abs(np.random.uniform(0, 0.02))),
            'close': self._last_price,
            'volume': np.random.uniform(1000, 5000),
            'buy_volume': np.random.uniform(400, 2500),
            'sell_volume': np.random.uniform(400, 2500),
            'liquidity_usd': np.random.uniform(10000, 50000),
            'fdv': np.random.uniform(100000, 500000),
        }
        
        return candle


if __name__ == '__main__':
    # Test sim engine
    logging.basicConfig(level=logging.INFO)
    
    print("\n" + "="*60)
    print("Simulation Engine Module Loaded")
    print("="*60)
    print("\nReady to run live simulations!")
    print("\nUsage:")
    print("  1. Compile strategy: policy = compiler.compile_strategy('strategy.yaml')")
    print("  2. Create config: config = SimConfig(...)")
    print("  3. Initialize: sim = SimEngine(policy, config)")
    print("  4. Start: sim.start()")
    print("  5. Monitor: state = sim.get_state()")
    print("  6. Stop: sim.stop()")

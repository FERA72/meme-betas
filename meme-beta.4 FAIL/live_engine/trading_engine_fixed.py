# live_engine/trading_engine.py
"""
TRADING ENGINE - Evaluates and trades tokens

FIXED: Now EVALUATES tokens immediately instead of just "watching"
"""

import asyncio  # For async operations
from typing import Dict, List, Optional  # For type hints
from datetime import datetime, timezone, timedelta  # For time
import logging  # For logging
import random  # For simulation
import json  # For JSON
from pathlib import Path  # For file paths
from sim_exec.simulator import ExecutionSimulator  # For simulation
from live_engine.price_fetcher import PriceFetcher  # For REAL price fetching

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TradingEngine:
    """
    Trading engine that evaluates and trades tokens
    
    NEW BEHAVIOR:
    - When a token is added, it's IMMEDIATELY EVALUATED
    - Shows WHY we entered or rejected
    - No more "watching" - we decide right away!
    """
    
    def __init__(self, bankroll: float, mode: str, database):
        """
        Initialize trading engine
        
        Args:
            bankroll: Starting capital (e.g., 50.0 for $50) - REPLACE ME with your amount
            mode: "simulate" or "live" - REPLACE ME based on what you want
            database: Database connection
        """
        # Capital management
        self.bankroll = bankroll  # Total capital
        self.available_capital = bankroll  # Available to trade
        
        # Mode (simulate or live)
        self.mode = mode
        
        # Database
        self.database = database
        
        # Positions: mint -> position_data
        # A "position" means we're currently holding this token
        self.positions: Dict[str, Dict] = {}
        
        # Watching tokens (candidates we haven't entered yet)
        self.watching_tokens: Dict[str, Dict] = {}
        
        # Token states (for price tracking)
        self.token_states: Dict[str, Dict] = {}
        
        # Closed trades (history)
        self.closed_trades: List[Dict] = []
        
        # Statistics
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_pnl = 0.0
        
        # Components
        self.agent = None  # ML agent (optional)
        self.simulator = ExecutionSimulator()  # For simulating trades
        self.dashboard = None  # Dashboard (optional)
        self.price_fetcher = PriceFetcher()  # For REAL prices in live mode
        
        # ALWAYS save to file as backup
        self.trades_file = Path("simulation_trades.jsonl")
        
        logger.info(f"✅ Trading Engine initialized: ${bankroll} bankroll in {mode} mode")
    
    async def initialize(self):
        """Initialize the engine (if needed)"""
        pass
    
    def set_agent(self, agent):
        """Set ML agent (optional)"""
        self.agent = agent
    
    def set_dashboard(self, dashboard):
        """Set dashboard for UI (optional)"""
        self.dashboard = dashboard
    
    def _save_trade_to_file(self, trade_data: Dict):
        """
        Always save trades to file as backup
        
        Args:
            trade_data: Trade information dictionary
        """
        try:
            # Open file in append mode
            with open(self.trades_file, 'a') as f:
                # Add timestamp
                trade_data['saved_at'] = datetime.now().isoformat()
                # Write as JSON line
                f.write(json.dumps(trade_data, default=str) + "\n")
            
            logger.info(f"💾 Saved {trade_data['action']} trade to file")
        
        except Exception as e:
            logger.error(f"Failed to save to file: {e}")
    
    async def add_token(self, token: Dict):
        """
        Add token and IMMEDIATELY EVALUATE for entry
        
        NEW BEHAVIOR:
        - No more just "watching"
        - We check RIGHT AWAY if it's a good entry
        - Show WHY we entered or rejected
        
        Args:
            token: Token data from scanner
        """
        mint = token['mint']
        
        # Skip if already have position
        if mint in self.positions:
            logger.debug(f"Already have position in {mint[:8]}")
            return
        
        # Skip if already watching
        if mint in self.watching_tokens:
            logger.debug(f"Already watching {mint[:8]}")
            return
        
        # Add to watching list
        self.watching_tokens[mint] = token
        
        # Initialize price state
        self.token_states[mint] = {
            'entry_price': token.get('price_usd', 0.00001),
            'current_price': token.get('price_usd', 0.00001),
            'trend': random.choice([1, 1, 1, -1]),  # For simulation
            'volatility': random.uniform(0.02, 0.08),  # For simulation
            'last_update': datetime.now(timezone.utc)
        }
        
        # IMMEDIATELY EVALUATE
        symbol = token.get('symbol', mint[:8])
        logger.info(f"🔍 EVALUATING {symbol}...")
        
        # Check entry conditions
        await self._evaluate_and_enter(mint)
    
    async def _evaluate_and_enter(self, mint: str):
        """
        Evaluate token and enter if good
        
        This replaces the old "watching" behavior with immediate evaluation
        
        Args:
            mint: Token mint address
        """
        token = self.watching_tokens.get(mint)
        if not token:
            return
        
        symbol = token.get('symbol', 'UNKNOWN')
        
        # === ENTRY CRITERIA ===
        # You can customize these - REPLACE ME with your own criteria
        
        # 1. Check age (prefer younger tokens for more upside)
        age_min = token.get('age_minutes', 0)
        if age_min > 30:  # Too old
            logger.info(f"   ❌ {symbol}: Too old ({age_min:.1f} minutes)")
            return
        
        # 2. Check liquidity (need enough to trade)
        liquidity = token.get('liquidity_usd', 0)
        if liquidity < 5000:  # Need at least $5k
            logger.info(f"   ❌ {symbol}: Low liquidity (${liquidity:,.0f})")
            return
        
        # 3. Check volume (need real trading)
        volume_24h = token.get('volume_24h_usd', 0)
        if volume_24h < 10000:  # Need at least $10k/day
            logger.info(f"   ❌ {symbol}: Low volume (${volume_24h:,.0f})")
            return
        
        # 4. Check trade frequency (need alive token)
        trades_per_min = token.get('trades_per_minute', 0)
        if trades_per_min < 3:  # At least 1 trade every 20 seconds
            logger.info(f"   ❌ {symbol}: Low activity ({trades_per_min:.1f} trades/min)")
            return
        
        # 5. Check buy/sell ratio (more buys = good)
        buy_sell_ratio = token.get('buy_sell_ratio', 0)
        if buy_sell_ratio < 1.0:  # Need more buys than sells
            logger.info(f"   ❌ {symbol}: More sells than buys ({buy_sell_ratio:.2f})")
            return
        
        # 6. Check we have capital
        if len(self.positions) >= 3:  # Max 3 positions - REPLACE ME if you want more
            logger.info(f"   ❌ {symbol}: Already have {len(self.positions)} positions")
            return
        
        if self.available_capital < 2.0:  # Need at least $2 - REPLACE ME for different amount
            logger.info(f"   ❌ {symbol}: Not enough capital (${self.available_capital:.2f})")
            return
        
        # === ALL CHECKS PASSED! ===
        
        # Calculate position size
        # Use 20% of bankroll for LOW risk tokens - REPLACE ME for different sizing
        position_size = self.available_capital * 0.20
        position_size = min(position_size, 3.0)  # Max $3 per position - REPLACE ME
        
        if position_size < 1.5:  # Min $1.5 - REPLACE ME
            logger.info(f"   ❌ {symbol}: Position too small (${position_size:.2f})")
            return
        
        # Get current price
        current_price = self.token_states[mint]['current_price']
        
        # Simulate buy (check if trade would work)
        result = self.simulator.simulate_buy(
            amount_usd=position_size,
            current_price=current_price,
            liquidity_usd=token.get('liquidity_usd', 10000),
            reserve_tokens=1000000000,
            volatility=1.0
        )
        
        # Check if buy would succeed
        if not result.success():
            logger.info(f"   ❌ {symbol}: Buy simulation failed ({result.error_message})")
            return
        
        # === CREATE POSITION ===
        position = {
            'mint': mint,
            'symbol': symbol,
            'entry_time': datetime.now(timezone.utc),
            'entry_price': result.actual_price,
            'entry_amount_usd': position_size,
            'tokens': result.tokens_received,
            'peak_price': result.actual_price,
            'peak_value': position_size,
            'token_data': token
        }
        
        # Add to positions
        self.positions[mint] = position
        
        # Reduce available capital
        self.available_capital -= position_size
        
        # Show WHY we entered
        logger.info(f"   ✅ ENTERING {symbol}:")
        logger.info(f"      📊 Liquidity: ${liquidity:,.0f}")
        logger.info(f"      📈 Volume 24h: ${volume_24h:,.0f}")
        logger.info(f"      ⚡ Trades/min: {trades_per_min:.1f}")
        logger.info(f"      💹 Buy/Sell: {buy_sell_ratio:.2f}")
        logger.info(f"      💰 Position: ${position_size:.2f} @ ${result.actual_price:.8f}")
        
        # Print to dashboard if available
        if self.dashboard:
            self.dashboard.render_simple_update(
                f"🟢 ENTERED: {symbol} @ ${position['entry_price']:.8f}"
            )
            self.dashboard.render_simple_update(
                f"   💰 Cost: ${position_size:.2f} | Liq: ${liquidity:,.0f} | Vol: ${volume_24h:,.0f}"
            )
        
        # Save to file AND database
        trade_data = {
            'mint': mint,
            'symbol': symbol,
            'action': 'BUY',
            'executed_at': position['entry_time'].isoformat(),
            'amount_usd': position_size,
            'price': result.actual_price,
            'tokens': result.tokens_received,
            'liquidity_usd': liquidity,
            'volume_24h_usd': volume_24h,
            'trades_per_minute': trades_per_min,
            'buy_sell_ratio': buy_sell_ratio
        }
        
        self._save_trade_to_file(trade_data)
        
        if self.database:
            try:
                await self.database.save_trade(trade_data)
            except Exception as e:
                logger.error(f"DB save error: {e}")
    
    async def process_decisions(self):
        """
        Main processing loop
        
        This:
        1. Updates prices
        2. Checks for exits on existing positions
        3. Re-evaluates watching tokens (in case they got better)
        """
        # Update prices
        if self.mode == "simulate":
            self._update_prices()  # Sync simulation
        else:
            await self._fetch_real_prices()  # Async real price fetch
        
        # Check exits for existing positions
        for mint in list(self.positions.keys()):
            await self._check_exit(mint)
        
        # Re-evaluate watching tokens (they might be good now)
        for mint in list(self.watching_tokens.keys()):
            if mint not in self.positions:  # Don't re-enter
                await self._evaluate_and_enter(mint)
    
    def _update_prices(self):
        """
        Update prices - SIMULATED for simulate mode
        
        In simulation mode, we use a random walk to simulate price movement
        This is NOT used in live mode (we fetch real prices)
        """
        now = datetime.now(timezone.utc)
        
        if self.mode == "simulate":
            # SIMULATION MODE: Use random walk
            for mint, state in self.token_states.items():
                elapsed = (now - state['last_update']).total_seconds()
                
                if elapsed < 1:
                    continue
                
                # Random walk with trend
                change_pct = random.gauss(0, state['volatility'])
                
                # Add trend bias
                if state['trend'] > 0:
                    change_pct += random.uniform(0.01, 0.03)
                else:
                    change_pct -= random.uniform(0.01, 0.02)
                
                # Update price
                state['current_price'] *= (1 + change_pct)
                
                # Occasionally switch trend
                if random.random() < 0.05:
                    state['trend'] *= -1
                
                state['last_update'] = now
    
    async def _fetch_real_prices(self):
        """
        Fetch REAL prices from DexScreener/BirdEye (live mode only)
        
        This gets the actual current price for each token we're tracking
        """
        if self.mode != "live":
            return
        
        now = datetime.now(timezone.utc)
        
        # Fetch prices for all tokens we're tracking
        for mint in list(self.token_states.keys()):
            state = self.token_states[mint]
            
            # Only fetch if it's been > 2 seconds since last update
            elapsed = (now - state['last_update']).total_seconds()
            if elapsed < 2:
                continue
            
            try:
                # Get token data for fallback price
                token_data = (
                    self.watching_tokens.get(mint) or 
                    self.positions.get(mint, {}).get('token_data', {})
                )
                
                fallback_price = state.get('current_price') or token_data.get('price_usd')
                if not fallback_price or fallback_price <= 0:
                    fallback_price = 0.00001
                
                # Fetch REAL price from DexScreener/BirdEye
                price = await self.price_fetcher.get_price(mint, fallback=fallback_price, token_data=token_data)
                
                if price and price > 0:
                    state['current_price'] = price
                    state['last_update'] = now
                else:
                    # If can't get price, mark token as potentially dead
                    logger.warning(f"Could not fetch price for {mint[:8]}")
            
            except Exception as e:
                logger.error(f"Error fetching price for {mint[:8]}: {e}")
    
    async def _check_exit(self, mint: str):
        """
        Check if we should exit a position
        
        Exit conditions: - REPLACE ME with your own exit strategy
        - Hit +25% profit (take profit)
        - Hit -8% loss (stop loss)
        - Held for 15+ minutes (time stop)
        - Hit +12% and held 8+ minutes (quick win)
        - Down -3% and held 10+ minutes (cut loss)
        
        Args:
            mint: Token mint address
        """
        position = self.positions[mint]
        
        # Get current price
        state = self.token_states.get(mint)
        if not state:
            return
        
        current_price = state['current_price']
        
        # Calculate current value
        current_value = position['tokens'] * current_price
        
        # Update peak if higher
        if current_value > position['peak_value']:
            position['peak_price'] = current_price
            position['peak_value'] = current_value
        
        # Calculate PnL
        pnl_usd = current_value - position['entry_amount_usd']
        pnl_pct = (pnl_usd / position['entry_amount_usd']) * 100
        
        # Calculate hold time
        hold_time = (datetime.now(timezone.utc) - position['entry_time']).total_seconds() / 60
        
        # === EXIT CONDITIONS ===
        should_exit = False
        reason = ""
        
        if pnl_pct >= 25:  # REPLACE ME - take profit level
            should_exit = True
            reason = "take_profit"
        
        elif pnl_pct <= -8:  # REPLACE ME - stop loss level
            should_exit = True
            reason = "stop_loss"
        
        elif hold_time >= 15:  # REPLACE ME - max hold time
            should_exit = True
            reason = "time_exit"
        
        elif pnl_pct > 12 and hold_time >= 8:  # REPLACE ME - quick win
            should_exit = True
            reason = "quick_win"
        
        elif pnl_pct < -3 and hold_time >= 10:  # REPLACE ME - cut loss
            should_exit = True
            reason = "cut_loss"
        
        # Don't exit if not triggered
        if not should_exit:
            return
        
        # === SIMULATE SELL ===
        result = self.simulator.simulate_sell(
            tokens_to_sell=position['tokens'],
            current_price=current_price,
            liquidity_usd=10000,
            reserve_tokens=1000000000,
            volatility=1.0
        )
        
        # Check if sell would succeed
        if not result.success():
            logger.warning(f"Sell simulation failed for {position['symbol']}: {result.error_message}")
            return
        
        # === EXIT POSITION ===
        
        # Calculate final PnL
        exit_value = result.actual_amount_usd
        final_pnl = exit_value - position['entry_amount_usd']
        final_pnl_pct = (final_pnl / position['entry_amount_usd']) * 100
        
        # Update stats
        self.available_capital += exit_value
        self.total_trades += 1
        self.total_pnl += final_pnl
        
        if final_pnl > 0:
            self.winning_trades += 1
        else:
            self.losing_trades += 1
        
        # Create trade record
        trade = {
            'mint': mint,
            'symbol': position['symbol'],
            'entry_time': position['entry_time'],
            'exit_time': datetime.now(timezone.utc),
            'entry_price': position['entry_price'],
            'exit_price': result.actual_price,
            'pnl_usd': final_pnl,
            'pnl_pct': final_pnl_pct,
            'hold_minutes': hold_time,
            'reason': reason
        }
        
        self.closed_trades.append(trade)
        
        # Log exit
        emoji = "✅" if final_pnl > 0 else "❌"
        
        logger.info(
            f"{emoji} EXITED {position['symbol']} @ ${result.actual_price:.8f} | "
            f"PnL: ${final_pnl:+.2f} ({final_pnl_pct:+.1f}%) | "
            f"Reason: {reason}"
        )
        
        if self.dashboard:
            self.dashboard.render_simple_update(
                f"{emoji} CLOSED: {position['symbol']} | "
                f"Net: {final_pnl_pct:+.2f}% (${final_pnl:+.2f}) - {reason}"
            )
        
        # Save to file AND database
        trade_data = {
            'mint': mint,
            'symbol': position['symbol'],
            'action': 'SELL',
            'executed_at': trade['exit_time'].isoformat(),
            'amount_usd': exit_value,
            'price': result.actual_price,
            'pnl_usd': final_pnl,
            'pnl_pct': final_pnl_pct,
            'entry_price': position['entry_price'],
            'exit_price': result.actual_price,
            'hold_minutes': hold_time,
            'reason': reason
        }
        
        self._save_trade_to_file(trade_data)
        
        if self.database:
            try:
                await self.database.save_trade(trade_data)
            except Exception as e:
                logger.error(f"DB save error: {e}")
        
        # Remove position
        del self.positions[mint]
    
    async def update_positions(self):
        """Additional updates if needed"""
        pass
    
    def get_stats(self):
        """
        Get current statistics
        
        Returns:
            Dictionary with stats
        """
        win_rate = (self.winning_trades / max(1, self.total_trades)) * 100
        
        return {
            'bankroll': self.available_capital,
            'total_pnl': self.total_pnl,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'win_rate': win_rate,
            'active_positions': len(self.positions)
        }
    
    def get_positions(self):
        """
        Get current positions
        
        Returns:
            List of position dictionaries
        """
        result = []
        now = datetime.now(timezone.utc)
        
        for mint, pos in self.positions.items():
            state = self.token_states.get(mint)
            if not state:
                continue
            
            current_price = state['current_price']
            current_value = pos['tokens'] * current_price
            pnl_usd = current_value - pos['entry_amount_usd']
            pnl_pct = (pnl_usd / pos['entry_amount_usd']) * 100
            hold_time = (now - pos['entry_time']).total_seconds() / 60
            
            result.append({
                'symbol': pos['symbol'],
                'pnl_usd': pnl_usd,
                'pnl_pct': pnl_pct,
                'hold_minutes': hold_time,
                'amount_usd': pos['entry_amount_usd']
            })
        
        return result
    
    def get_recent_trades(self, limit=None):
        """
        Get closed trades
        
        Args:
            limit: Max number to return (None = all trades)
            
        Returns:
            List of closed trades (newest first)
        """
        # Return ALL trades if no limit, otherwise return last N
        if limit is None:
            return self.closed_trades  # Return all trades
        else:
            return self.closed_trades[-limit:]  # Return last N trades

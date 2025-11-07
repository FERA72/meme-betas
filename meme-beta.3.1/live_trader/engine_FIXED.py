# live_trader/engine.py
"""
Live Trading Engine - AI-POWERED DECISION MAKING

The bot now uses its trained ML model to make decisions!
No more hard-coded rules - it learns from experience.
"""
import asyncio  # Python's library for running async code (non-blocking operations)
import aiohttp  # Library for making HTTP requests asynchronously
from datetime import datetime, timezone, timedelta  # For working with dates and times
from typing import List, Dict, Optional, Tuple  # Type hints to make code clearer
import os  # For accessing environment variables
import sys
from pathlib import Path

# Add the parent directory to the path so we can import our modules
sys.path.append(str(Path(__file__).parent.parent))

# Import our custom modules
from db import database as db
from .position import Position, PositionStatus
from .tracker import OutcomeTracker
from .dashboard import Dashboard
from model_core.ai_decision import AIDecisionMaker


class LiveTradingEngine:
    """
    AI-Powered Trading Engine
    
    Uses trained ML model to make BUY/HOLD/SELL decisions!
    """
    
    def __init__(self, initial_bankroll: float = None, model_path: Optional[str] = None):
        # ===== BANKROLL SETTINGS =====
        # This is how much money the bot starts with
        if initial_bankroll is None:
            initial_bankroll = float(os.getenv("DEFAULT_BANKROLL", "50"))
        
        self.bankroll = initial_bankroll  # Current cash available
        self.initial_bankroll = initial_bankroll  # Remember starting amount
        
        # ===== AI DECISION MAKER =====
        print("\n🧠 Initializing AI Decision Maker...")
        self.ai = AIDecisionMaker(model_path=model_path)
        
        # Check if we have a trained AI model
        if self.ai.has_model():
            print("✅ AI model loaded - Bot will make its own decisions!")
            self.use_ai = True
            # AI decides confidence threshold (how sure it needs to be before buying)
            self.min_confidence = float(os.getenv("AI_MIN_CONFIDENCE", "0.55"))
        else:
            print("⚠️  No AI model - Using fallback rules")
            print("   Train a model first: python cli.py train --days 7")
            self.use_ai = False
            # Fallback to basic thresholds FROM .ENV!
            # These are the minimum values a token needs to be considered
            self.min_score_to_trade = float(os.getenv("MIN_SCORE_TO_TRADE", "25"))
            self.min_liquidity_usd = float(os.getenv("MIN_LIQUIDITY_USD", "800"))
            print(f"   Min Score: {self.min_score_to_trade}")
            print(f"   Min Liquidity: ${self.min_liquidity_usd:,.0f}")
        
        # ===== POSITION SETTINGS =====
        # How many trades can be open at the same time
        self.max_positions = int(os.getenv("MAX_CONCURRENT_POSITIONS", "3"))
        # What percentage of bankroll to use per trade (0.20 = 20%)
        self.position_size_pct = float(os.getenv("MAX_POSITION_SIZE_PCT", "0.20"))
        
        # ===== RISK MANAGEMENT =====
        # Stop loss: exit if we lose this much (0.10 = 10%)
        self.stop_loss_pct = float(os.getenv("STOP_LOSS_PCT", "0.10")) * 100
        # Take profit: exit if we gain this much (0.30 = 30%)
        self.take_profit_pct = float(os.getenv("TAKE_PROFIT_PCT", "0.30")) * 100
        
        # ===== TRADING FEES =====
        # Raydium charges a fee for each trade
        self.raydium_fee_pct = float(os.getenv("RAYDIUM_FEE_PCT", "0.25"))
        # Slippage is when price moves while executing
        self.slippage_pct = float(os.getenv("SLIPPAGE_EST_PCT", "0.50"))
        # Total cost to enter a trade
        self.total_entry_cost_pct = self.raydium_fee_pct + self.slippage_pct
        # Total cost to exit a trade
        self.total_exit_cost_pct = self.raydium_fee_pct + self.slippage_pct
        # Total cost for a complete trade (buy + sell)
        self.total_round_trip_cost_pct = self.total_entry_cost_pct + self.total_exit_cost_pct
        
        # ===== EXIT RULES =====
        # How long to hold a position before force-closing (in minutes)
        self.max_hold_time_min = int(os.getenv("MAX_HOLD_TIME_MIN", "60"))
        # Trailing stop: lock in profits if price goes up then drops
        self.trail_stop_activation = float(os.getenv("TRAIL_STOP_ACTIVATION", "10"))
        self.trail_stop_pct = float(os.getenv("TRAIL_STOP_PCT", "0.50"))
        
        # ===== TRACKING =====
        # Objects to track outcomes and display dashboard
        self.outcome_tracker = OutcomeTracker()
        self.dashboard = Dashboard()
        self.dashboard.initial_bankroll = initial_bankroll
        
        # ===== STATE =====
        self.startup_time = datetime.now(timezone.utc)  # When the bot started
        self.last_scan_id = 0  # Track last token we processed
        self.session: Optional[aiohttp.ClientSession] = None  # HTTP session
        self.update_interval = 5  # How often to check for updates (seconds)
        self.positions: List[Position] = []  # List of all trades
        
        # ===== STATISTICS =====
        self.tokens_evaluated = 0  # How many tokens we've looked at
        # Count of AI decisions
        self.ai_decisions = {
            'BUY': 0,
            'HOLD': 0,
            'SELL': 0
        }
        self.entries_made = 0  # How many trades we've entered
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session for making web requests"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Cleanup - close HTTP session when done"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def can_open_position(self) -> bool:
        """
        Check if we can open a new position
        Returns True if we have room for more trades, False otherwise
        """
        # Count how many positions are currently open
        open_positions = len([p for p in self.positions if p.is_open()])
        
        # Can't open more if we're at max
        if open_positions >= self.max_positions:
            return False
        
        # Need at least $5 to open a position
        min_position_size = 5
        if self.bankroll < min_position_size * 1.01:
            return False
        
        return True
    
    def calculate_position_size(self) -> float:
        """
        Calculate position size based on bankroll
        Returns: dollar amount to invest in this trade
        """
        # Calculate based on percentage of bankroll
        position_size = self.bankroll * self.position_size_pct
        
        # Make sure we invest at least $5
        min_position = 5
        if position_size < min_position:
            position_size = min_position
        
        return position_size
    
    async def fetch_new_tokens(self) -> List[Dict]:
        """
        Fetch newly scanned tokens from database
        
        🔧 FIXED: Now looks back 30 minutes instead of only tokens after startup
        This ensures the bot can trade on tokens that were scanned before it started
        """
        try:
            # Connect to database
            conn = db.get_connection()
            cursor = conn.cursor()
            
            # DEBUG: Check what's in the database (only on first run)
            cursor.execute("""
                SELECT COUNT(*), MIN(created_at), MAX(created_at)
                FROM token_features
            """)
            total_count, min_time, max_time = cursor.fetchone()
            
            if self.last_scan_id == 0:  # First run
                print(f"\n📊 Database status:")
                print(f"   Total tokens in DB: {total_count}")
                print(f"   Time range: {min_time} to {max_time}")
                print(f"   Bot startup: {self.startup_time}")
                print(f"   Looking for tokens from last 30 minutes...\n")
            
            # 🔧 FIX: Look at recent tokens (last 30 minutes) instead of only after startup
            # This way we can trade on tokens that were scanned before bot started
            lookback_time = datetime.now(timezone.utc) - timedelta(minutes=30)
            
            # Get ALL features for tokens from the database
            # This SQL query retrieves token data with all the features the AI needs
            cursor.execute("""
                SELECT 
                    tf.id, c.id, c.mint, c.symbol,
                    tf.score, tf.price_usd, tf.liq_usd,
                    tf.fdv, tf.market_cap, tf.fdv_to_liq,
                    tf.age_min, tf.vol_5m_usd, tf.vol_15m_usd,
                    tf.vol_1h_usd, tf.vol_24h_usd, tf.vol_pulse_15m,
                    tf.vol_to_liq_24h, tf.buys_5m, tf.sells_5m,
                    tf.buys_1h, tf.sells_1h, tf.buy_sell_ratio_tx,
                    tf.price_change_5m, tf.price_change_1h, tf.price_change_24h,
                    tf.holders, tf.holders_delta_15m, tf.holders_delta_60m,
                    tf.top5_pct, tf.pool_count,
                    tf.created_at, tf.regime, tf.is_winner
                FROM token_features tf
                JOIN coins c ON c.id = tf.coin_id
                WHERE tf.created_at > %s
                AND tf.id > %s
                ORDER BY tf.created_at ASC
                LIMIT 20
            """, (
                lookback_time,  # 🔧 FIX: Use lookback_time instead of startup_time
                self.last_scan_id
            ))
            
            rows = cursor.fetchall()
            
            # Convert database rows into dictionaries
            tokens = []
            for row in rows:
                # Create a dictionary with all token information
                token = {
                    'feature_id': row[0],
                    'coin_id': row[1],
                    'mint': row[2],  # Unique identifier for the token
                    'symbol': row[3],  # Token name (e.g. "DOGE")
                    'score': row[4],  # Scanner quality score
                    'price': row[5],  # Current price in USD
                    'liquidity': row[6],  # How much money is in the pool
                    'liq_usd': row[6],
                    'fdv': row[7],  # Fully diluted valuation
                    'market_cap': row[8],
                    'fdv_to_liq': row[9],
                    'age_min': row[10],  # How old the token is
                    'vol_5m_usd': row[11],  # Volume in last 5 minutes
                    'vol_15m_usd': row[12],
                    'vol_1h_usd': row[13],
                    'vol_24h_usd': row[14],
                    'vol_pulse_15m': row[15],
                    'vol_to_liq_24h': row[16],
                    'buys_5m': row[17],
                    'sells_5m': row[18],
                    'buys_1h': row[19],
                    'sells_1h': row[20],
                    'buy_sell_ratio_tx': row[21],
                    'price_change_5m': row[22],
                    'price_change_1h': row[23],
                    'price_change_24h': row[24],
                    'holders': row[25],
                    'holders_delta_15m': row[26],
                    'holders_delta_60m': row[27],
                    'top5_pct': row[28],
                    'pool_count': row[29],
                    'scanned_at': row[30],
                    'regime': row[31],
                    'is_winner': row[32]
                }
                tokens.append(token)
                
                # Update our tracking of last processed token
                if row[0] > self.last_scan_id:
                    self.last_scan_id = row[0]
            
            # Close database connection
            cursor.close()
            conn.close()
            
            # 🔧 FIX: Show how many tokens we found
            if tokens:
                print(f"✅ Found {len(tokens)} new tokens to evaluate")
            
            return tokens
            
        except Exception as e:
            print(f"❌ Error fetching new tokens: {e}")
            import traceback
            traceback.print_exc()  # Print full error details
            return []
    
    async def get_current_price(self, mint: str) -> Optional[float]:
        """
        Fetch current price from DexScreener API
        
        Args:
            mint: The unique token identifier
            
        Returns:
            Current price in USD, or None if not found
        """
        try:
            session = await self.get_session()
            # Build URL to fetch token data
            url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
            
            # Make HTTP request
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    pairs = data.get("pairs", [])
                    
                    if pairs:
                        # Filter for Raydium pairs on Solana
                        raydium_pairs = [
                            p for p in pairs
                            if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                        ]
                        
                        if raydium_pairs:
                            # Sort by liquidity and pick the biggest pool
                            raydium_pairs.sort(
                                key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                                reverse=True
                            )
                            # Get price from the most liquid pool
                            price = float(raydium_pairs[0].get("priceUsd", 0))
                            return price if price > 0 else None
            
            return None
            
        except Exception as e:
            print(f"Error fetching price for {mint[:8]}: {e}")
            return None
    
    def should_enter_position(self, token: Dict) -> Tuple[bool, str]:
        """
        AI-POWERED DECISION MAKING!
        
        The bot uses its trained model to decide whether to enter.
        
        Args:
            token: Dictionary with token information
            
        Returns:
            (should_enter, reason) tuple
            - should_enter: True if we should buy, False if not
            - reason: Explanation of the decision
        """
        self.tokens_evaluated += 1
        
        # Check if we have capacity for more trades
        if not self.can_open_position():
            return False, "No capacity (max positions reached)"
        
        # Use AI to decide if we have a trained model
        if self.use_ai:
            # Ask the AI: should we enter this trade?
            should_enter, confidence, reason = self.ai.should_enter(
                token,
                min_confidence=self.min_confidence
            )
            
            # Track what action the AI recommended
            action, _, _ = self.ai.decide(token)
            self.ai_decisions[action] += 1
            
            # If AI says yes, print the decision
            if should_enter:
                print(f"🧠 AI DECISION: ENTER {token['symbol']}")
                print(f"   Confidence: {confidence:.0%}")
                print(f"   Reason: {reason}")
                print(f"   Score: {token.get('score', 0):.1f} | Liq: ${token.get('liquidity', 0):,.0f}")
            
            return should_enter, reason
        
        # Fallback to simple rules if no AI model loaded
        else:
            score = token.get('score', 0)
            liquidity = token.get('liquidity', 0)
            symbol = token.get('symbol', '???')
            
            # SHOW EVERY TOKEN EVALUATION (every 5th one to avoid spam)
            if self.tokens_evaluated % 5 == 0:
                print(f"\n🔍 Evaluating: {symbol}")
                print(f"   Score: {score:.1f} (need {self.min_score_to_trade})")
                print(f"   Liquidity: ${liquidity:,.0f} (need ${self.min_liquidity_usd:,.0f})")
            
            # Rule 1: Check liquidity (must have enough money in the pool)
            if liquidity < self.min_liquidity_usd:
                if self.tokens_evaluated % 5 == 0:
                    print(f"   ❌ REJECTED: Low liquidity")
                return False, f"Low liquidity ${liquidity:.0f}"
            
            # Rule 2: Check score (must be good enough)
            if score >= 50:
                print(f"\n✅ ENTERING: {symbol} (High score {score:.1f})")
                return True, f"High score {score:.1f}"
            elif score >= self.min_score_to_trade:
                print(f"\n✅ ENTERING: {symbol} (Good score {score:.1f})")
                return True, f"Good score {score:.1f}"
            else:
                if self.tokens_evaluated % 5 == 0:
                    print(f"   ❌ REJECTED: Low score")
                return False, f"Low score {score:.1f}"
    
    def should_exit_position(self, position: Position) -> tuple[bool, str]:
        """
        Decide if we should exit a position
        
        Checks multiple exit conditions:
        - Stop loss: if we're losing too much
        - Take profit: if we're winning enough
        - Time exit: if we've held too long
        - Trailing stop: if price went up but is now dropping
        
        Returns:
            (should_exit, reason) tuple
        """
        # Exit if we hit stop loss
        if position.pnl_pct <= -self.stop_loss_pct:
            return True, "stop_loss"
        
        # Exit if we hit take profit
        if position.pnl_pct >= self.take_profit_pct:
            return True, "take_profit"
        
        # Exit if we've held too long
        if position.hold_duration_min >= self.max_hold_time_min:
            return True, "time_exit"
        
        # Trailing stop: lock in profits if price dropped from peak
        if position.max_profit_pct > self.trail_stop_activation:
            trail_exit_level = position.max_profit_pct * self.trail_stop_pct
            if position.pnl_pct < trail_exit_level:
                return True, "trail_stop"
        
        return False, ""
    
    async def open_position(self, token: Dict, reason: str):
        """
        Open a new position with FEE AWARENESS
        
        This is where we actually "buy" a token
        """
        try:
            # Calculate how much to invest
            position_size = self.calculate_position_size()
            
            # Calculate fees (they eat into our position)
            entry_fee = position_size * (self.raydium_fee_pct / 100)
            entry_slippage = position_size * (self.slippage_pct / 100)
            total_entry_cost = entry_fee + entry_slippage
            # The actual position is smaller after fees
            effective_position = position_size - total_entry_cost
            
            # Create a Position object to track this trade
            position = Position(
                coin_id=token['coin_id'],
                mint=token['mint'],
                symbol=token['symbol'],
                entry_time=datetime.now(timezone.utc),
                entry_price=token['price'],
                entry_score=token.get('score', 0),
                position_size_usd=effective_position
            )
            
            # Add to our list of positions
            self.positions.append(position)
            # Subtract from bankroll
            self.bankroll -= position_size
            self.entries_made += 1
            
            # Print entry information
            self.dashboard.render_simple_update(
                f"🟢 ENTERED: {position.symbol} @ ${position.entry_price:.8f}"
            )
            self.dashboard.render_simple_update(
                f"   🧠 {reason}"
            )
            self.dashboard.render_simple_update(
                f"   💰 Cost: ${self.dashboard.format_number(position_size)} | Position: ${self.dashboard.format_number(effective_position)} | Fees: ${self.dashboard.format_number(total_entry_cost)}"
            )
            self.dashboard.render_simple_update(
                f"   🔗 https://dexscreener.com/solana/{position.mint}"
            )
            
        except Exception as e:
            print(f"Error opening position: {e}")
    
    async def close_position(self, position: Position, exit_reason: str):
        """
        Close a position with FEE AWARENESS
        
        This is where we "sell" a token
        """
        try:
            exit_price = position.current_price
            timestamp = datetime.now(timezone.utc)
            
            # Calculate value before exit fees
            position_value_before_fees = position.position_size_usd * (1 + position.pnl_pct / 100)
            
            # Calculate exit fees
            exit_fee = position_value_before_fees * (self.raydium_fee_pct / 100)
            exit_slippage = position_value_before_fees * (self.slippage_pct / 100)
            total_exit_cost = exit_fee + exit_slippage
            
            # Final value after all fees
            final_value = position_value_before_fees - total_exit_cost
            
            # Mark position as closed
            position.close(exit_price, exit_reason, timestamp)
            
            # Calculate true profit/loss (accounting for fees)
            true_pnl_usd = final_value - position.position_size_usd
            true_pnl_pct = (true_pnl_usd / position.position_size_usd) * 100
            
            # Add money back to bankroll
            self.bankroll += final_value
            
            # Record the outcome for statistics
            outcome = position.get_summary()
            outcome['pnl_usd'] = true_pnl_usd
            outcome['pnl_pct'] = true_pnl_pct
            outcome['exit_fees_usd'] = total_exit_cost
            self.outcome_tracker.record_outcome(outcome)
            
            # Print exit information
            result_emoji = "✅" if true_pnl_pct > 0 else "❌"
            self.dashboard.render_simple_update(
                f"{result_emoji} CLOSED: {position.symbol} | Net: {self.format_pct(true_pnl_pct)} (${self.format_usd(true_pnl_usd)}) - {exit_reason}"
            )
            
        except Exception as e:
            print(f"Error closing position: {e}")
    
    def format_pct(self, pct: float) -> str:
        """Format percentage for display"""
        return f"+{pct:.2f}%" if pct >= 0 else f"{pct:.2f}%"
    
    def format_usd(self, amount: float) -> str:
        """Format USD amount for display"""
        return f"{amount:+,.2f}"
    
    async def update_positions(self):
        """
        Update all open positions
        
        This checks current prices and decides if any positions should be closed
        """
        # Get list of all open positions
        open_positions = [p for p in self.positions if p.is_open()]
        
        for position in open_positions:
            try:
                # Fetch current price from DexScreener
                current_price = await self.get_current_price(position.mint)
                
                if current_price and current_price > 0:
                    # Update position with new price
                    position.update_price(current_price, datetime.now(timezone.utc))
                    
                    # Check if we should exit
                    should_exit, reason = self.should_exit_position(position)
                    
                    if should_exit:
                        await self.close_position(position, reason)
                else:
                    # If can't get price after 5 minutes, assume rugged
                    if position.hold_duration_min > 5:
                        position.update_price(0, datetime.now(timezone.utc))
                        await self.close_position(position, "rugged")
                
            except Exception as e:
                print(f"Error updating position {position.symbol}: {e}")
    
    async def run_trading_loop(self):
        """
        Main trading loop with AI DECISION MAKING
        
        This is the heart of the bot - it runs continuously:
        1. Checks for new tokens from the scanner
        2. Decides whether to enter trades
        3. Updates existing positions
        4. Displays dashboard
        """
        # Print header
        print("\n" + "=" * 80)
        print("🤖 AI-POWERED TRADING SIMULATOR - BETA 3.1")
        print("=" * 80)
        print(f"\n💰 Bankroll: ${self.initial_bankroll:,.2f}")
        print(f"📊 Max Positions: {self.max_positions}")
        print(f"💼 Position Size: {self.position_size_pct * 100:.0f}%")
        print(f"🛑 Stop Loss: {self.stop_loss_pct:.0f}%")
        print(f"🎯 Take Profit: {self.take_profit_pct:.0f}%")
        
        if self.use_ai:
            print(f"\n🧠 AI MODE: ENABLED")
            print(f"   The bot will make its own decisions based on learned experience!")
            print(f"   Min Confidence: {self.min_confidence:.0%}")
        else:
            print(f"\n⚠️  FALLBACK MODE: No AI model loaded")
            print(f"   Using simple rules. Train a model: python cli.py train --days 7")
        
        print("=" * 80 + "\n")
        
        # Loop counters
        update_counter = 0
        stats_counter = 0
        dashboard_refresh_interval = 3  # Refresh every 3 cycles
        
        try:
            # MAIN LOOP - runs forever until you press Ctrl+C
            while True:
                # STEP 1: Check for new scanned tokens from database
                new_tokens = await self.fetch_new_tokens()
                
                # STEP 2: Evaluate each new token
                for token in new_tokens:
                    # Ask: should we enter this trade?
                    should_enter, reason = self.should_enter_position(token)
                    
                    # If yes, open a position
                    if should_enter:
                        await self.open_position(token, reason)
                
                # STEP 3: Update existing positions (check prices, exit conditions)
                await self.update_positions()
                
                # STEP 4: Show AI stats periodically
                stats_counter += 1
                if self.use_ai and stats_counter >= 30:  # Every 30 cycles (~2.5 min)
                    print(f"\n📊 AI STATISTICS:")
                    print(f"   Tokens evaluated: {self.tokens_evaluated}")
                    print(f"   AI Decisions: BUY={self.ai_decisions['BUY']}, HOLD={self.ai_decisions['HOLD']}, SELL={self.ai_decisions['SELL']}")
                    print(f"   Entries made: {self.entries_made}")
                    print()
                    stats_counter = 0
                
                # STEP 5: Refresh dashboard periodically
                update_counter += 1
                if update_counter >= dashboard_refresh_interval:
                    # Get statistics
                    stats = self.outcome_tracker.get_stats()
                    closed_positions = [p for p in self.positions if not p.is_open()]
                    recent_trades = [p.get_summary() for p in closed_positions[-10:]]
                    
                    # Render the full dashboard
                    self.dashboard.render(
                        self.bankroll,
                        self.positions,
                        stats,
                        recent_trades
                    )
                    update_counter = 0
                
                # Wait before next loop iteration
                await asyncio.sleep(self.update_interval)
                
        except KeyboardInterrupt:
            # User pressed Ctrl+C
            print("\n\n⏸️  Stopping simulation...")
            await self.close_all_positions()
        finally:
            # Cleanup
            await self.close()
            self.print_final_stats()
    
    async def close_all_positions(self):
        """Close all open positions (used when stopping bot)"""
        open_positions = [p for p in self.positions if p.is_open()]
        for position in open_positions:
            await self.close_position(position, "manual_close")
    
    def print_final_stats(self):
        """Print final statistics when bot stops"""
        print("\n" + "=" * 80)
        print("FINAL STATISTICS")
        print("=" * 80)
        
        stats = self.outcome_tracker.get_stats()
        
        print(f"\n💰 Final Bankroll: ${self.bankroll:,.2f}")
        print(f"📊 Total PnL: ${stats['total_pnl']:+,.2f} ({self.format_pct((self.bankroll - self.initial_bankroll) / self.initial_bankroll * 100)})")
        print(f"\n📈 Total Trades: {stats['total_trades']}")
        print(f"✅ Wins: {stats['winning_trades']} ({stats['win_rate']:.1f}%)")
        print(f"❌ Losses: {stats['losing_trades']}")
        
        if self.use_ai:
            print(f"\n🧠 AI Performance:")
            print(f"   Tokens evaluated: {self.tokens_evaluated}")
            print(f"   BUY signals: {self.ai_decisions['BUY']}")
            print(f"   HOLD signals: {self.ai_decisions['HOLD']}")
            print(f"   SELL signals: {self.ai_decisions['SELL']}")
            print(f"   Entries made: {self.entries_made}")
            if self.ai_decisions['BUY'] > 0:
                entry_rate = (self.entries_made / self.ai_decisions['BUY']) * 100
                print(f"   Entry rate: {entry_rate:.1f}% (of BUY signals)")
        
        print("\n" + "=" * 80)

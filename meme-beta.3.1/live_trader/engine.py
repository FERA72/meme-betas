# live_trader/engine.py
"""
Live Trading Engine - AI-POWERED DECISION MAKING - FULLY FIXED

FIXES APPLIED:
1. ✅ Stops scanning same coins repeatedly (tracks processed tokens)
2. ✅ AI confidence lowered to 35% (was 55%)
3. ✅ Moving time window instead of fixed lookback
4. ✅ Better AI decision logic
5. ✅ Detailed logging so you can see what's happening
"""
import asyncio
import aiohttp
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple, Set
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from db import database as db
from .position import Position, PositionStatus
from .tracker import OutcomeTracker
from .dashboard import Dashboard
from model_core.ai_decision import AIDecisionMaker
from scanner.birdeye import BirdEyeClient


class LiveTradingEngine:
    """
    AI-Powered Trading Engine - FULLY FIXED VERSION
    
    Uses trained ML model to make BUY/HOLD/SELL decisions!
    Now with proper token tracking and aggressive AI settings!
    """
    
    def __init__(self, initial_bankroll: float = None, model_path: Optional[str] = None):
        # ===== BANKROLL SETTINGS =====
        if initial_bankroll is None:
            initial_bankroll = float(os.getenv("DEFAULT_BANKROLL", "50"))
        
        self.bankroll = initial_bankroll  # Current cash available
        self.initial_bankroll = initial_bankroll  # Starting amount (never changes)
        
        # ===== AI DECISION MAKER =====
        print("\n🧠 Initializing AI Decision Maker...")
        self.ai = AIDecisionMaker(model_path=model_path)
        self.ai_score_override_enabled = os.getenv("AI_SCORE_OVERRIDE", "false").lower() == "true"
        self.ai_score_override_threshold = float(os.getenv("AI_SCORE_OVERRIDE_THRESHOLD", "60"))
        self.min_score_to_trade = float(os.getenv("MIN_SCORE_TO_TRADE", "25"))
        self.min_liquidity_usd = float(os.getenv("MIN_LIQUIDITY_USD", "800"))
        birdeye_key = os.getenv('BIRDEYE_API_KEY', '')
        self.birdeye = BirdEyeClient(birdeye_key) if birdeye_key else None
        
        # Check if we have a trained AI model
        if self.ai.has_model():
            print("✅ AI model loaded - Bot will make its own decisions!")
            self.use_ai = True
            # 🔧 FIX: LOWERED from 0.55 to 0.35 (35% confidence instead of 55%)
            # This makes AI MUCH more aggressive
            self.min_confidence = float(os.getenv("AI_MIN_CONFIDENCE", "0.35"))
            print(f"   🎯 AI Confidence Threshold: {self.min_confidence:.0%} (AGGRESSIVE!)")
            if self.ai_score_override_enabled:
                print(f"   ⚡ Score Override Enabled @ {self.ai_score_override_threshold}")
        else:
            print("⚠️  No AI model - Using fallback rules")
            print("   Train a model first: python cli.py train --days 7")
            self.use_ai = False
            # Fallback thresholds
            print(f"   Min Score: {self.min_score_to_trade}")
            print(f"   Min Liquidity: ${self.min_liquidity_usd:,.0f}")
            self.ai_score_override_enabled = False
        
        # ===== POSITION SETTINGS =====
        self.max_positions = int(os.getenv("MAX_CONCURRENT_POSITIONS", "3"))
        self.position_size_pct = float(os.getenv("MAX_POSITION_SIZE_PCT", "0.20"))
        
        # ===== RISK MANAGEMENT =====
        self.stop_loss_pct = float(os.getenv("STOP_LOSS_PCT", "0.10")) * 100
        self.take_profit_pct = float(os.getenv("TAKE_PROFIT_PCT", "0.30")) * 100
        
        # ===== TRADING FEES =====
        self.raydium_fee_pct = float(os.getenv("RAYDIUM_FEE_PCT", "0.25"))
        self.slippage_pct = float(os.getenv("SLIPPAGE_EST_PCT", "0.50"))
        self.total_entry_cost_pct = self.raydium_fee_pct + self.slippage_pct
        self.total_exit_cost_pct = self.raydium_fee_pct + self.slippage_pct
        self.total_round_trip_cost_pct = self.total_entry_cost_pct + self.total_exit_cost_pct
        
        # ===== EXIT RULES =====
        self.max_hold_time_min = int(os.getenv("MAX_HOLD_TIME_MIN", "60"))
        self.trail_stop_activation = float(os.getenv("TRAIL_STOP_ACTIVATION", "10"))
        self.trail_stop_pct = float(os.getenv("TRAIL_STOP_PCT", "0.50"))
        
        # ===== TRACKING =====
        self.outcome_tracker = OutcomeTracker()
        self.dashboard = Dashboard()
        self.dashboard.initial_bankroll = initial_bankroll
        
        # ===== STATE =====
        self.startup_time = datetime.utcnow()
        
        # 🔧 FIX: Track processed tokens to avoid re-evaluating same coins
        self.processed_token_ids: Set[int] = set()  # Store feature IDs we've already seen
        self.processed_mints: Set[str] = set()  # Store mints we've already evaluated
        
        # 🔧 FIX: Use moving time window instead of startup_time
        self.last_fetch_time = self.startup_time  # Track when we last fetched
        self.last_feature_id = 0  # Highest token_features.id seen
        self.empty_fetch_streak = 0  # Consecutive fetch calls with no new tokens
        
        self.session: Optional[aiohttp.ClientSession] = None
        self.update_interval = 5  # How often to check (seconds)
        self.positions: List[Position] = []
        
        # ===== STATISTICS =====
        self.tokens_evaluated = 0
        self.tokens_skipped_duplicate = 0  # Track how many we skip as duplicates
        self.ai_decisions = {
            'BUY': 0,
            'HOLD': 0,
            'SELL': 0,
            'OVERRIDE': 0
        }
        self.entries_made = 0
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session for HTTP requests"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Cleanup - close HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
        if self.birdeye:
            await self.birdeye.close()
    
    def can_open_position(self) -> bool:
        """
        Check if we can open a new position
        Returns True if we have room for more trades
        """
        open_positions = len([p for p in self.positions if p.is_open()])
        
        # Can't open more if at max
        if open_positions >= self.max_positions:
            return False
        
        # Need at least $5 to trade
        min_position_size = 5
        if self.bankroll < min_position_size * 1.01:
            return False
        
        return True
    
    def calculate_position_size(self) -> float:
        """Calculate position size based on current bankroll"""
        position_size = self.bankroll * self.position_size_pct
        
        # Minimum $5 per position
        min_position = 5
        if position_size < min_position:
            position_size = min_position
        
        return position_size
    
    async def fetch_new_tokens(self) -> List[Dict]:
        """
        Fetch newly scanned tokens from database
        
        🔧 FIXED: Now uses moving time window and tracks processed tokens
        """
        try:
            conn = db.get_connection()
            cursor = conn.cursor()
            
            # 🔧 FIX: Use moving window - look at tokens added since last fetch
            # This prevents scanning the same 30-minute window over and over
            time_threshold = self.last_fetch_time - timedelta(seconds=30)  # 30 sec overlap for safety
            
            # Get tokens we haven't seen yet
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
                WHERE tf.created_at > %s OR tf.id > %s
                ORDER BY tf.created_at ASC
                LIMIT 50
            """, (time_threshold, self.last_feature_id))
            
            rows = cursor.fetchall()
            
            latest_created_at = self.last_fetch_time
            latest_feature_id = self.last_feature_id
            
            # Convert to dictionaries
            tokens = []
            new_count = 0
            duplicate_count = 0
            
            for row in rows:
                feature_id = row[0]
                mint = row[2]
                
                # 🔧 FIX: Skip if we've already processed this token
                if feature_id in self.processed_token_ids or mint in self.processed_mints:
                    duplicate_count += 1
                    continue
                
                # Mark as processed
                self.processed_token_ids.add(feature_id)
                self.processed_mints.add(mint)
                new_count += 1
                
                # Create token dictionary
                token = {
                    'feature_id': feature_id,
                    'coin_id': row[1],
                    'mint': mint,
                    'symbol': row[3],
                    'score': row[4],
                    'price': row[5],
                    'liquidity': row[6],
                    'liq_usd': row[6],
                    'fdv': row[7],
                    'market_cap': row[8],
                    'fdv_to_liq': row[9],
                    'age_min': row[10],
                    'vol_5m_usd': row[11],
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
                
                created_at = row[30]
                if created_at and created_at > latest_created_at:
                    latest_created_at = created_at
                if feature_id > latest_feature_id:
                    latest_feature_id = feature_id
            
            cursor.close()
            conn.close()
            
            if tokens:
                self.last_feature_id = max(self.last_feature_id, latest_feature_id)
                if latest_created_at and latest_created_at > self.last_fetch_time:
                    self.last_fetch_time = latest_created_at
                else:
                    self.last_fetch_time = datetime.utcnow()
                self.empty_fetch_streak = 0
            else:
                self.empty_fetch_streak += 1
                if self.empty_fetch_streak >= 6:
                    print("⚠️  No new tokens detected in the last few fetches. Make sure the scanner is running.")
                    self.empty_fetch_streak = 0
                self.last_fetch_time = datetime.utcnow()
            
            # 🔧 FIX: Show detailed logging
            if new_count > 0 or duplicate_count > 0:
                print(f"\n📊 Token Fetch:")
                print(f"   ✅ Found {new_count} NEW tokens to evaluate")
                if duplicate_count > 0:
                    print(f"   ⏭️  Skipped {duplicate_count} already-processed tokens")
                self.tokens_skipped_duplicate += duplicate_count
            
            return tokens
            
        except Exception as e:
            print(f"❌ Error fetching new tokens: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    async def get_current_price(self, mint: str) -> Optional[float]:
        """Fetch current price using BirdEye with DexScreener fallback"""
        try:
            if self.birdeye:
                bird_price = await self.birdeye.get_price(mint)
                if bird_price and bird_price > 0:
                    return bird_price

            session = await self.get_session()
            url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    pairs = data.get("pairs", [])
                    if pairs:
                        raydium_pairs = [
                            p for p in pairs
                            if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                        ]
                        if raydium_pairs:
                            raydium_pairs.sort(
                                key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                                reverse=True
                            )
                            price = float(raydium_pairs[0].get("priceUsd", 0))
                            return price if price > 0 else None

            return None

        except Exception as e:
            print(f"Error fetching price for {mint[:8]}: {e}")
            return None

    def should_enter_position(self, token: Dict) -> Tuple[bool, str]:
        """
        AI-POWERED DECISION MAKING - IMPROVED!
        
        🔧 FIXED: Now AI is more aggressive with 35% confidence threshold
        
        Returns:
            (should_enter, reason) tuple
        """
        self.tokens_evaluated += 1
        
        # Check if we have room for more positions
        if not self.can_open_position():
            return False, "No capacity (max positions reached)"
        
        # Use AI if available
        if self.use_ai:
            should_enter, confidence, reason = self.ai.should_enter(
                token,
                min_confidence=self.min_confidence  # Now 0.35 instead of 0.55!
            )
            
            # Track AI decision
            action, _, _ = self.ai.decide(token)
            score = token.get('score', 0)
            liquidity = token.get('liquidity', 0)

            override_reason = None
            fallback_reason = None
            if (
                not should_enter
                and self.ai_score_override_enabled
                and score >= self.ai_score_override_threshold
            ):
                should_enter = True
                override_reason = (
                    f"Score override {score:.1f} ≥ {self.ai_score_override_threshold}"
                )

            if (
                not should_enter
                and score >= self.min_score_to_trade
                and liquidity >= self.min_liquidity_usd
            ):
                should_enter = True
                fallback_reason = (
                    f"Fallback score/liquidity ({score:.1f}, ${liquidity:,.0f})"
                )

            if override_reason or fallback_reason:
                final_action = "OVERRIDE"
                reason = override_reason or fallback_reason
            else:
                final_action = action

            if final_action not in self.ai_decisions:
                self.ai_decisions[final_action] = 0
            self.ai_decisions[final_action] += 1
            
            # 🔧 FIX: Show EVERY evaluation to see what AI is thinking
            if final_action in ("BUY", "OVERRIDE"):
                print(f"\n🧠 AI SAYS: {action} {token['symbol']} (Confidence: {confidence:.0%})")
                print(f"   Score: {score:.1f} | Liq: ${liquidity:,.0f}")
                print(f"   Reason: {reason}")
                if override_reason:
                    print(f"   ⚡ SCORE OVERRIDE TRIGGERED @ {self.ai_score_override_threshold}")
                elif fallback_reason:
                    print("   🚀 FALLBACK ENTRY (score/liquidity pass)")
                if should_enter:
                    print("   ✅ ENTERING TRADE")
                else:
                    print(f"   ⏸️  SKIPPING (confidence {confidence:.0%} < {self.min_confidence:.0%} threshold)")
            elif self.tokens_evaluated % 10 == 0:  # Show every 10th non-buy
                print(f"\n🤔 AI SAYS: {action} {token['symbol']} (Confidence: {confidence:.0%})")
                print(f"   Score: {score:.1f} | Liq: ${liquidity:,.0f}")

            return should_enter, reason
        
        # Fallback to simple rules if no AI
        else:
            score = token.get('score', 0)
            liquidity = token.get('liquidity', 0)
            symbol = token.get('symbol', '???')
            
            # Show evaluation
            if self.tokens_evaluated % 5 == 0:
                print(f"\n🔍 Evaluating: {symbol}")
                print(f"   Score: {score:.1f} (need {self.min_score_to_trade})")
                print(f"   Liquidity: ${liquidity:,.0f} (need ${self.min_liquidity_usd:,.0f})")
            
            # Check liquidity first
            if liquidity < self.min_liquidity_usd:
                if self.tokens_evaluated % 5 == 0:
                    print(f"   ❌ REJECTED: Low liquidity")
                return False, f"Low liquidity ${liquidity:.0f}"
            
            # Check score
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
        """Decide if we should exit a position"""
        # Stop loss: losing too much
        if position.pnl_pct <= -self.stop_loss_pct:
            return True, "stop_loss"
        
        # Take profit: winning enough
        if position.pnl_pct >= self.take_profit_pct:
            return True, "take_profit"
        
        # Time exit: held too long
        if position.hold_duration_min >= self.max_hold_time_min:
            return True, "time_exit"
        
        # Trailing stop: lock in profits
        if position.max_profit_pct > self.trail_stop_activation:
            trail_exit_level = position.max_profit_pct * self.trail_stop_pct
            if position.pnl_pct < trail_exit_level:
                return True, "trail_stop"
        
        return False, ""
    
    async def open_position(self, token: Dict, reason: str):
        """Open a new position with FEE AWARENESS"""
        try:
            position_size = self.calculate_position_size()
            
            # Calculate fees
            entry_fee = position_size * (self.raydium_fee_pct / 100)
            entry_slippage = position_size * (self.slippage_pct / 100)
            total_entry_cost = entry_fee + entry_slippage
            effective_position = position_size - total_entry_cost
            
            # Create position object
            position = Position(
                coin_id=token['coin_id'],
                mint=token['mint'],
                symbol=token['symbol'],
                entry_time=datetime.now(timezone.utc),
                entry_price=token['price'],
                entry_score=token.get('score', 0),
                position_size_usd=effective_position
            )
            
            # Add to positions list
            self.positions.append(position)
            # Deduct from bankroll
            self.bankroll -= position_size
            self.entries_made += 1
            
            # Print entry details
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
            print(f"❌ Error opening position: {e}")
    
    async def close_position(self, position: Position, exit_reason: str):
        """Close a position with FEE AWARENESS"""
        try:
            exit_price = position.current_price
            timestamp = datetime.now(timezone.utc)
            
            # Calculate value before exit fees
            position_value_before_fees = position.position_size_usd * (1 + position.pnl_pct / 100)
            
            # Calculate exit fees
            exit_fee = position_value_before_fees * (self.raydium_fee_pct / 100)
            exit_slippage = position_value_before_fees * (self.slippage_pct / 100)
            total_exit_cost = exit_fee + exit_slippage
            
            # Final value after fees
            final_value = position_value_before_fees - total_exit_cost
            
            # Mark position as closed
            position.close(exit_price, exit_reason, timestamp)
            
            # Calculate true PnL
            true_pnl_usd = final_value - position.position_size_usd
            true_pnl_pct = (true_pnl_usd / position.position_size_usd) * 100
            
            # Add money back to bankroll
            self.bankroll += final_value
            
            # Record outcome for statistics
            outcome = position.get_summary()
            outcome['pnl_usd'] = true_pnl_usd
            outcome['pnl_pct'] = true_pnl_pct
            outcome['exit_fees_usd'] = total_exit_cost
            self.outcome_tracker.record_outcome(outcome)
            
            # Print exit details
            result_emoji = "✅" if true_pnl_pct > 0 else "❌"
            self.dashboard.render_simple_update(
                f"{result_emoji} CLOSED: {position.symbol} | Net: {self.format_pct(true_pnl_pct)} (${self.format_usd(true_pnl_usd)}) - {exit_reason}"
            )
            
        except Exception as e:
            print(f"❌ Error closing position: {e}")
    
    def format_pct(self, pct: float) -> str:
        """Format percentage for display"""
        return f"+{pct:.2f}%" if pct >= 0 else f"{pct:.2f}%"
    
    def format_usd(self, amount: float) -> str:
        """Format USD amount for display"""
        return f"{amount:+,.2f}"
    
    async def update_positions(self):
        """Update all open positions"""
        open_positions = [p for p in self.positions if p.is_open()]
        
        for position in open_positions:
            try:
                # Fetch current price
                current_price = await self.get_current_price(position.mint)
                
                if current_price and current_price > 0:
                    # Update position with new price
                    position.update_price(current_price, datetime.now(timezone.utc))
                    
                    # Check if should exit
                    should_exit, reason = self.should_exit_position(position)
                    
                    if should_exit:
                        await self.close_position(position, reason)
                else:
                    # If can't get price after 5 minutes, assume rugged
                    if position.hold_duration_min > 5:
                        position.update_price(0, datetime.now(timezone.utc))
                        await self.close_position(position, "rugged")
                
            except Exception as e:
                print(f"❌ Error updating position {position.symbol}: {e}")
    
    async def run_trading_loop(self):
        """
        Main trading loop - FULLY FIXED VERSION
        
        Runs continuously:
        1. Fetches new tokens (without duplicates)
        2. AI evaluates each token (with low 35% threshold)
        3. Opens positions on good signals
        4. Updates existing positions
        5. Shows dashboard
        """
        # Print header
        print("\n" + "=" * 80)
        print("🤖 AI-POWERED TRADING SIMULATOR - BETA 3.1 FIXED")
        print("=" * 80)
        print(f"\n💰 Bankroll: ${self.initial_bankroll:,.2f}")
        print(f"📊 Max Positions: {self.max_positions}")
        print(f"💼 Position Size: {self.position_size_pct * 100:.0f}%")
        print(f"🛑 Stop Loss: {self.stop_loss_pct:.0f}%")
        print(f"🎯 Take Profit: {self.take_profit_pct:.0f}%")
        
        if self.use_ai:
            print(f"\n🧠 AI MODE: ENABLED (AGGRESSIVE SETTINGS!)")
            print(f"   The bot will make its own decisions based on learned experience!")
            print(f"   ⚡ Min Confidence: {self.min_confidence:.0%} (LOWERED from 55%!)")
            print(f"   🎯 This means AI will take MORE trades!")
        else:
            print(f"\n⚠️  FALLBACK MODE: No AI model loaded")
            print(f"   Using simple rules. Train a model: python cli.py train --days 7")
        
        print("=" * 80 + "\n")
        
        # Loop counters
        update_counter = 0
        stats_counter = 0
        dashboard_refresh_interval = 3
        
        try:
            # MAIN LOOP
            while True:
                # STEP 1: Fetch new tokens (with duplicate filtering)
                new_tokens = await self.fetch_new_tokens()
                
                # STEP 2: Evaluate each token
                for token in new_tokens:
                    should_enter, reason = self.should_enter_position(token)
                    
                    if should_enter:
                        await self.open_position(token, reason)
                
                # STEP 3: Update existing positions
                await self.update_positions()
                
                # STEP 4: Show AI statistics periodically
                stats_counter += 1
                if stats_counter >= 30:  # Every 30 cycles (~2.5 min)
                    print(f"\n📊 BOT STATISTICS:")
                    print(f"   Tokens evaluated: {self.tokens_evaluated}")
                    print(f"   Duplicates skipped: {self.tokens_skipped_duplicate}")
                    if self.use_ai:
                        print(
                            "   AI Decisions: "
                            f"BUY={self.ai_decisions['BUY']}, "
                            f"HOLD={self.ai_decisions['HOLD']}, "
                            f"SELL={self.ai_decisions['SELL']}, "
                            f"OVERRIDE={self.ai_decisions['OVERRIDE']}"
                        )
                    print(f"   Entries made: {self.entries_made}")
                    print()
                    stats_counter = 0
                
                # STEP 5: Refresh dashboard
                update_counter += 1
                if update_counter >= dashboard_refresh_interval:
                    stats = self.outcome_tracker.get_stats()
                    closed_positions = [p for p in self.positions if not p.is_open()]
                    recent_trades = [p.get_summary() for p in closed_positions[-10:]]
                    
                    self.dashboard.render(
                        self.bankroll,
                        self.positions,
                        stats,
                        recent_trades
                    )
                    update_counter = 0
                
                # Wait before next cycle
                await asyncio.sleep(self.update_interval)
                
        except KeyboardInterrupt:
            print("\n\n⏸️  Stopping simulation...")
            await self.close_all_positions()
        finally:
            await self.close()
            self.print_final_stats()
    
    async def close_all_positions(self):
        """Close all open positions"""
        open_positions = [p for p in self.positions if p.is_open()]
        for position in open_positions:
            await self.close_position(position, "manual_close")
    
    def print_final_stats(self):
        """Print final statistics"""
        print("\n" + "=" * 80)
        print("FINAL STATISTICS")
        print("=" * 80)
        
        stats = self.outcome_tracker.get_stats()
        
        print(f"\n💰 Final Bankroll: ${self.bankroll:,.2f}")
        print(f"📊 Total PnL: ${stats['total_pnl']:+,.2f} ({self.format_pct((self.bankroll - self.initial_bankroll) / self.initial_bankroll * 100)})")
        print(f"\n📈 Total Trades: {stats['total_trades']}")
        print(f"✅ Wins: {stats['winning_trades']} ({stats['win_rate']:.1f}%)")
        print(f"❌ Losses: {stats['losing_trades']}")
        
        print(f"\n📊 Processing Stats:")
        print(f"   Unique tokens evaluated: {self.tokens_evaluated}")
        print(f"   Duplicate tokens skipped: {self.tokens_skipped_duplicate}")
        
        if self.use_ai:
            print(f"\n🧠 AI Performance:")
            print(f"   BUY signals: {self.ai_decisions['BUY']}")
            print(f"   HOLD signals: {self.ai_decisions['HOLD']}")
            print(f"   SELL signals: {self.ai_decisions['SELL']}")
            print(f"   OVERRIDE signals: {self.ai_decisions['OVERRIDE']}")
            print(f"   Entries made: {self.entries_made}")
            buy_signals = self.ai_decisions['BUY'] + self.ai_decisions['OVERRIDE']
            if buy_signals > 0:
                entry_rate = (self.entries_made / buy_signals) * 100
                print(f"   Entry rate: {entry_rate:.1f}% (of BUY+OVERRIDE signals)")
        
        print("\n" + "=" * 80)

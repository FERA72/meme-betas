# live_trader/engine.py
"""
Live Trading Engine - AI-POWERED DECISION MAKING

The bot now uses its trained ML model to make decisions!
No more hard-coded rules - it learns from experience.
"""
import asyncio
import aiohttp
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple, Tuple, Tuple, Tuple, Tuple, Tuple, Tuple, Tuple
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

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
        if initial_bankroll is None:
            initial_bankroll = float(os.getenv("DEFAULT_BANKROLL", "50"))
        
        self.bankroll = initial_bankroll
        self.initial_bankroll = initial_bankroll
        
        # ===== AI DECISION MAKER =====
        print("\n🧠 Initializing AI Decision Maker...")
        self.ai = AIDecisionMaker(model_path=model_path)
        
        if self.ai.has_model():
            print("✅ AI model loaded - Bot will make its own decisions!")
            self.use_ai = True
            # AI decides confidence threshold
            self.min_confidence = float(os.getenv("AI_MIN_CONFIDENCE", "0.55"))
        else:
            print("⚠️  No AI model - Using fallback rules")
            print("   Train a model first: python cli.py train --days 7")
            self.use_ai = False
            # Fallback to basic thresholds FROM .ENV!
            self.min_score_to_trade = float(os.getenv("MIN_SCORE_TO_TRADE", "25"))
            self.min_liquidity_usd = float(os.getenv("MIN_LIQUIDITY_USD", "800"))
            print(f"   Min Score: {self.min_score_to_trade}")
            print(f"   Min Liquidity: ${self.min_liquidity_usd:,.0f}")
        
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
        self.startup_time = datetime.now(timezone.utc)
        self.last_scan_id = 0
        self.session: Optional[aiohttp.ClientSession] = None
        self.update_interval = 5
        self.positions: List[Position] = []
        
        # ===== STATISTICS =====
        self.tokens_evaluated = 0
        self.ai_decisions = {
            'BUY': 0,
            'HOLD': 0,
            'SELL': 0
        }
        self.entries_made = 0
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Cleanup"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def can_open_position(self) -> bool:
        """Check if we can open a new position"""
        open_positions = len([p for p in self.positions if p.is_open()])
        
        if open_positions >= self.max_positions:
            return False
        
        min_position_size = 5
        if self.bankroll < min_position_size * 1.01:
            return False
        
        return True
    
    def calculate_position_size(self) -> float:
        """Calculate position size based on bankroll"""
        position_size = self.bankroll * self.position_size_pct
        
        min_position = 5
        if position_size < min_position:
            position_size = min_position
        
        return position_size
    
    async def fetch_new_tokens(self) -> List[Dict]:
        """Fetch newly scanned tokens from database"""
        try:
            conn = db.get_connection()
            cursor = conn.cursor()
            
            # DEBUG: Check what's in the database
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
                print(f"   Looking for tokens AFTER startup...\n")
            
            # CHANGE: Look at recent tokens (last 30 minutes) instead of only after startup
            # This way we can trade on tokens that were scanned before bot started
            lookback_time = datetime.now(timezone.utc) - timedelta(minutes=30)
            
            # Get ALL features for tokens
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
                self.startup_time, 
                self.last_scan_id
            ))
            
            rows = cursor.fetchall()
            
            tokens = []
            for row in rows:
                token = {
                    'feature_id': row[0],
                    'coin_id': row[1],
                    'mint': row[2],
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
                
                if row[0] > self.last_scan_id:
                    self.last_scan_id = row[0]
            
            cursor.close()
            conn.close()
            
            return tokens
            
        except Exception as e:
            print(f"Error fetching new tokens: {e}")
            return []
    
    async def get_current_price(self, mint: str) -> Optional[float]:
        """Fetch current price from DexScreener"""
        try:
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
        AI-POWERED DECISION MAKING!
        
        The bot uses its trained model to decide whether to enter.
        
        Returns:
            (should_enter, reason) tuple
        """
        self.tokens_evaluated += 1
        
        # Check if we have capacity
        if not self.can_open_position():
            return False, "No capacity (max positions reached)"
        
        # Use AI to decide
        if self.use_ai:
            should_enter, confidence, reason = self.ai.should_enter(
                token,
                min_confidence=self.min_confidence
            )
            
            # Track AI decisions
            action, _, _ = self.ai.decide(token)
            self.ai_decisions[action] += 1
            
            if should_enter:
                print(f"🧠 AI DECISION: ENTER {token['symbol']}")
                print(f"   Confidence: {confidence:.0%}")
                print(f"   Reason: {reason}")
                print(f"   Score: {token.get('score', 0):.1f} | Liq: ${token.get('liquidity', 0):,.0f}")
            
            return should_enter, reason
        
        # Fallback to simple rules if no AI
        else:
            score = token.get('score', 0)
            liquidity = token.get('liquidity', 0)
            symbol = token.get('symbol', '???')
            
            # SHOW EVERY TOKEN EVALUATION
            if self.tokens_evaluated % 5 == 0:  # Show every 5th token
                print(f"\n🔍 Evaluating: {symbol}")
                print(f"   Score: {score:.1f} (need {self.min_score_to_trade})")
                print(f"   Liquidity: ${liquidity:,.0f} (need ${self.min_liquidity_usd:,.0f})")
            
            if liquidity < self.min_liquidity_usd:
                if self.tokens_evaluated % 5 == 0:
                    print(f"   ❌ REJECTED: Low liquidity")
                return False, f"Low liquidity ${liquidity:.0f}"
            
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
        if position.pnl_pct <= -self.stop_loss_pct:
            return True, "stop_loss"
        
        if position.pnl_pct >= self.take_profit_pct:
            return True, "take_profit"
        
        if position.hold_duration_min >= self.max_hold_time_min:
            return True, "time_exit"
        
        if position.max_profit_pct > self.trail_stop_activation:
            trail_exit_level = position.max_profit_pct * self.trail_stop_pct
            if position.pnl_pct < trail_exit_level:
                return True, "trail_stop"
        
        return False, ""
    
    async def open_position(self, token: Dict, reason: str):
        """Open a new position with FEE AWARENESS"""
        try:
            position_size = self.calculate_position_size()
            
            # Fee calculation
            entry_fee = position_size * (self.raydium_fee_pct / 100)
            entry_slippage = position_size * (self.slippage_pct / 100)
            total_entry_cost = entry_fee + entry_slippage
            effective_position = position_size - total_entry_cost
            
            position = Position(
                coin_id=token['coin_id'],
                mint=token['mint'],
                symbol=token['symbol'],
                entry_time=datetime.now(timezone.utc),
                entry_price=token['price'],
                entry_score=token.get('score', 0),
                position_size_usd=effective_position
            )
            
            self.positions.append(position)
            self.bankroll -= position_size
            self.entries_made += 1
            
            # Print entry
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
        """Close a position with FEE AWARENESS"""
        try:
            exit_price = position.current_price
            timestamp = datetime.now(timezone.utc)
            
            position_value_before_fees = position.position_size_usd * (1 + position.pnl_pct / 100)
            
            exit_fee = position_value_before_fees * (self.raydium_fee_pct / 100)
            exit_slippage = position_value_before_fees * (self.slippage_pct / 100)
            total_exit_cost = exit_fee + exit_slippage
            
            final_value = position_value_before_fees - total_exit_cost
            
            position.close(exit_price, exit_reason, timestamp)
            
            true_pnl_usd = final_value - position.position_size_usd
            true_pnl_pct = (true_pnl_usd / position.position_size_usd) * 100
            
            self.bankroll += final_value
            
            outcome = position.get_summary()
            outcome['pnl_usd'] = true_pnl_usd
            outcome['pnl_pct'] = true_pnl_pct
            outcome['exit_fees_usd'] = total_exit_cost
            self.outcome_tracker.record_outcome(outcome)
            
            result_emoji = "✅" if true_pnl_pct > 0 else "❌"
            self.dashboard.render_simple_update(
                f"{result_emoji} CLOSED: {position.symbol} | Net: {self.format_pct(true_pnl_pct)} (${self.format_usd(true_pnl_usd)}) - {exit_reason}"
            )
            
        except Exception as e:
            print(f"Error closing position: {e}")
    
    def format_pct(self, pct: float) -> str:
        return f"+{pct:.2f}%" if pct >= 0 else f"{pct:.2f}%"
    
    def format_usd(self, amount: float) -> str:
        return f"{amount:+,.2f}"
    
    async def update_positions(self):
        """Update all open positions"""
        open_positions = [p for p in self.positions if p.is_open()]
        
        for position in open_positions:
            try:
                current_price = await self.get_current_price(position.mint)
                
                if current_price and current_price > 0:
                    position.update_price(current_price, datetime.now(timezone.utc))
                    should_exit, reason = self.should_exit_position(position)
                    
                    if should_exit:
                        await self.close_position(position, reason)
                else:
                    if position.hold_duration_min > 5:
                        position.update_price(0, datetime.now(timezone.utc))
                        await self.close_position(position, "rugged")
                
            except Exception as e:
                print(f"Error updating position {position.symbol}: {e}")
    
    async def run_trading_loop(self):
        """Main trading loop with AI DECISION MAKING"""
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
        
        update_counter = 0
        stats_counter = 0
        dashboard_refresh_interval = 3
        
        try:
            while True:
                # 1. Check for new scanned tokens
                new_tokens = await self.fetch_new_tokens()
                
                for token in new_tokens:
                    should_enter, reason = self.should_enter_position(token)
                    
                    if should_enter:
                        await self.open_position(token, reason)
                
                # 2. Update existing positions
                await self.update_positions()
                
                # 3. Show AI stats periodically
                stats_counter += 1
                if self.use_ai and stats_counter >= 30:  # Every 30 cycles (~2.5 min)
                    print(f"\n📊 AI STATISTICS:")
                    print(f"   Tokens evaluated: {self.tokens_evaluated}")
                    print(f"   AI Decisions: BUY={self.ai_decisions['BUY']}, HOLD={self.ai_decisions['HOLD']}, SELL={self.ai_decisions['SELL']}")
                    print(f"   Entries made: {self.entries_made}")
                    print()
                    stats_counter = 0
                
                # 4. Refresh dashboard periodically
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

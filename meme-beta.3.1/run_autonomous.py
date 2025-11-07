"""
AUTONOMOUS TRADING ENGINE - With Live Dashboard!

Shows you everything in real-time:
- What tokens are being evaluated
- Entry/exit decisions
- Current positions & PnL
- Recent trades
"""

import asyncio
import aiohttp
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple
import os
import sys
from pathlib import Path
from collections import defaultdict

sys.path.append(str(Path(__file__).parent.parent))

from db import database as db
from model_core.autonomous_agent import AutonomousAgent


class Position:
    """Position with PnL tracking"""
    
    def __init__(self, mint: str, symbol: str, entry_mc: float, entry_time: datetime, size_usd: float, entry_id: int = None):
        self.mint = mint
        self.symbol = symbol
        self.entry_mc = entry_mc
        self.entry_time = entry_time
        self.size_usd = size_usd
        self.remaining_usd = size_usd
        self.entry_id = entry_id or id(self)
        
        self.current_mc = entry_mc
        self.peak_mc = entry_mc
        self.last_update = entry_time
        self.closed = False
        
        self.realized_pnl = 0.0
        self.exits = []
    
    @property
    def pnl_pct(self) -> float:
        if self.entry_mc == 0:
            return 0.0
        return ((self.current_mc - self.entry_mc) / self.entry_mc) * 100
    
    @property
    def pnl_usd(self) -> float:
        return self.remaining_usd * (self.pnl_pct / 100)
    
    @property
    def peak_pnl_pct(self) -> float:
        if self.entry_mc == 0:
            return 0.0
        return ((self.peak_mc - self.entry_mc) / self.entry_mc) * 100
    
    @property
    def time_held_min(self) -> float:
        return (self.last_update - self.entry_time).total_seconds() / 60
    
    @property
    def amount_remaining_pct(self) -> float:
        return (self.remaining_usd / self.size_usd) * 100 if self.size_usd > 0 else 0
    
    def is_open(self) -> bool:
        return not self.closed and self.remaining_usd > 0.50
    
    def update(self, current_mc: float, timestamp: datetime):
        self.current_mc = current_mc
        self.last_update = timestamp
        
        if current_mc > self.peak_mc:
            self.peak_mc = current_mc
    
    def sell_partial(self, percentage: float, timestamp: datetime) -> float:
        amount_to_sell = self.remaining_usd * percentage
        sale_value = amount_to_sell * (self.current_mc / self.entry_mc)
        pnl = sale_value - amount_to_sell
        
        self.remaining_usd -= amount_to_sell
        self.realized_pnl += pnl
        
        self.exits.append({
            'timestamp': timestamp,
            'action': f'SELL_{int(percentage*100)}',
            'amount_sold_usd': amount_to_sell,
            'pnl': pnl,
            'mc_at_exit': self.current_mc
        })
        
        if self.remaining_usd < 0.50:
            self.closed = True
        
        return pnl
    
    def get_summary(self) -> Dict:
        """Get position summary for dashboard"""
        return {
            'symbol': self.symbol,
            'mint': self.mint,
            'entry_mc': self.entry_mc,
            'current_mc': self.current_mc,
            'pnl_pct': self.pnl_pct,
            'pnl_usd': self.pnl_usd,
            'time_held_min': self.time_held_min,
            'exit_reason': self.exits[-1]['action'] if self.exits else None
        }


class AutonomousTrader:
    """
    Autonomous ML trader with LIVE DASHBOARD
    """
    
    def __init__(self, model_path: str, initial_bankroll: float = None):
        # Load ML model
        print(f"🧠 Loading autonomous agent from: {model_path}")
        self.agent = AutonomousAgent()
        self.agent.load(model_path)
        print(f"✅ Model loaded: {self.agent.model_id}")
        
        # Bankroll
        if initial_bankroll is None:
            initial_bankroll = float(os.getenv("DEFAULT_BANKROLL", "50"))
        
        self.bankroll = initial_bankroll
        self.initial_bankroll = initial_bankroll
        
        # Positions
        self.positions: List[Position] = []
        self.position_counter = 0
        
        # Settings
        self.max_positions = int(os.getenv("MAX_CONCURRENT_POSITIONS", "3"))
        self.position_size_pct = float(os.getenv("MAX_POSITION_SIZE_PCT", "0.20"))
        self.min_position_size = 5.0
        
        # Fees
        self.entry_fee_pct = 0.75
        self.exit_fee_pct = 0.75
        
        # State
        self.startup_time = datetime.now(timezone.utc)
        self.last_scan_id = 0
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Stats
        self.total_trades = 0
        self.winning_trades = 0
        self.closed_trades = []
        
        # Cache
        self.price_cache = {}
        self.cache_ttl = 5
        
        print(f"\n💰 Configuration:")
        print(f"   Bankroll: ${self.bankroll:,.2f}")
        print(f"   Max Positions: {self.max_positions}")
        print(f"   Position Size: {self.position_size_pct*100:.0f}%")
        print(f"   Fees: Entry {self.entry_fee_pct:.2f}% | Exit {self.exit_fee_pct:.2f}%")
    
    async def get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def fetch_market_data(self, mint: str) -> Optional[Tuple[float, float]]:
        """Fetch (price, mc) with caching"""
        # Check cache
        if mint in self.price_cache:
            cached_data, cached_time = self.price_cache[mint]
            age = (datetime.now() - cached_time).total_seconds()
            if age < self.cache_ttl:
                return cached_data
        
        # Fetch fresh
        try:
            session = await self.get_session()
            url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
            
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    pairs = data.get("pairs", [])
                    
                    if pairs:
                        raydium_pairs = [p for p in pairs if p.get("dexId") == "raydium"]
                        
                        if raydium_pairs:
                            raydium_pairs.sort(key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)), reverse=True)
                            pair = raydium_pairs[0]
                            price = float(pair.get("priceUsd", 0))
                            mc = float(pair.get("marketCap", 0) or pair.get("fdv", 0))
                            
                            if price > 0 and mc > 0:
                                result = (price, mc)
                                self.price_cache[mint] = (result, datetime.now())
                                return result
            
            return None
        except Exception as e:
            return None
    
    async def fetch_new_tokens(self) -> List[Dict]:
        """Fetch new tokens from scanner"""
        try:
            conn = db.get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    tf.id, c.id, c.mint, c.symbol,
                    tf.score, tf.price_usd, tf.liq_usd, tf.market_cap,
                    tf.created_at, tf.age_min,
                    tf.vol_5m_usd, tf.vol_15m_usd,
                    tf.buys_5m, tf.sells_5m,
                    tf.holders, tf.top5_pct, tf.fdv,
                    tf.buy_sell_ratio_tx
                FROM token_features tf
                JOIN coins c ON c.id = tf.coin_id
                WHERE tf.created_at > %s
                AND tf.id > %s
                ORDER BY tf.created_at ASC
                LIMIT 50
            """, (self.startup_time, self.last_scan_id))
            
            rows = cursor.fetchall()
            
            tokens = []
            for row in rows:
                token = {
                    'feature_id': row[0],
                    'coin_id': row[1],
                    'mint': row[2],
                    'symbol': row[3],
                    'score': row[4],
                    'price_usd': row[5],
                    'liq_usd': row[6],
                    'market_cap': row[7],
                    'scanned_at': row[8],
                    'age_min': row[9],
                    'vol_5m_usd': row[10],
                    'vol_15m_usd': row[11],
                    'buys_5m': row[12],
                    'sells_5m': row[13],
                    'holders': row[14],
                    'top5_pct': row[15],
                    'fdv': row[16],
                    'buy_sell_ratio_tx': row[17]
                }
                tokens.append(token)
                
                if row[0] > self.last_scan_id:
                    self.last_scan_id = row[0]
            
            cursor.close()
            conn.close()
            
            return tokens
        except Exception as e:
            print(f"❌ Error fetching tokens: {e}")
            return []
    
    async def make_decision(self, token: Dict, existing_positions: List[Position]) -> Tuple[str, float]:
        """Ask ML model for decision"""
        market_features = {
            'score': token.get('score', 0),
            'liq_usd': token.get('liq_usd', 0),
            'market_cap': token.get('market_cap', 0),
            'fdv': token.get('fdv', 0),
            'age_min': token.get('age_min', 0),
            'vol_5m_usd': token.get('vol_5m_usd', 0),
            'vol_15m_usd': token.get('vol_15m_usd', 0),
            'buys_5m': token.get('buys_5m', 0),
            'sells_5m': token.get('sells_5m', 0),
            'holders': token.get('holders', 0),
            'top5_pct': token.get('top5_pct', 0)
        }
        
        # Position state if we have positions
        if existing_positions:
            largest_pos = max(existing_positions, key=lambda p: p.remaining_usd)
            position_state = {
                'entry_mc': largest_pos.entry_mc,
                'current_pnl_pct': largest_pos.pnl_pct,
                'time_held_min': largest_pos.time_held_min,
                'amount_remaining': largest_pos.amount_remaining_pct / 100,
                'peak_profit_pct': largest_pos.peak_pnl_pct
            }
        else:
            position_state = None
        
        action, confidence = self.agent.decide_action(market_features, position_state)
        return action, confidence
    
    async def execute_buy(self, token: Dict):
        """Execute BUY"""
        open_positions = [p for p in self.positions if p.is_open()]
        if len(open_positions) >= self.max_positions:
            return
        
        position_size = max(self.bankroll * self.position_size_pct, self.min_position_size)
        if position_size > self.bankroll:
            position_size = self.bankroll * 0.95
        
        fees = position_size * (self.entry_fee_pct / 100)
        effective_size = position_size - fees
        
        self.position_counter += 1
        position = Position(
            mint=token['mint'],
            symbol=token['symbol'],
            entry_mc=token['market_cap'],
            entry_time=datetime.now(timezone.utc),
            size_usd=effective_size,
            entry_id=self.position_counter
        )
        
        self.positions.append(position)
        self.bankroll -= position_size
        
        print(f"\n🟢 ENTERED: {position.symbol} | MC: ${position.entry_mc:,.0f} | Size: ${effective_size:.2f}")
        print(f"   💸 Fees: ${fees:.2f} | 💰 Bankroll now: ${self.bankroll:.2f}")
    
    async def execute_sell(self, position: Position, action: str):
        """Execute SELL"""
        if action == "SELL_25":
            pct = 0.25
        elif action == "SELL_50":
            pct = 0.50
        else:
            pct = 1.0
        
        amount_to_sell = position.remaining_usd * pct
        sale_value = amount_to_sell * (position.current_mc / position.entry_mc)
        exit_fees = sale_value * (self.exit_fee_pct / 100)
        net_proceeds = sale_value - exit_fees
        
        pnl = position.sell_partial(pct, datetime.now(timezone.utc))
        
        self.bankroll += net_proceeds
        self.total_trades += 1
        if pnl > 0:
            self.winning_trades += 1
        
        # Track closed trade
        if position.closed:
            self.closed_trades.append(position.get_summary())
        
        emoji = "✅" if pnl > 0 else "❌"
        print(f"\n{emoji} {action}: {position.symbol} | MC: ${position.current_mc:,.0f}")
        print(f"   📊 PnL: ${pnl:+.2f} ({position.pnl_pct:+.1f}%) | 💰 Bankroll now: ${self.bankroll:.2f}")
    
    async def update_positions(self):
        """Update all positions"""
        open_positions = [p for p in self.positions if p.is_open()]
        
        for position in open_positions:
            data = await self.fetch_market_data(position.mint)
            
            if data:
                price, mc = data
                position.update(mc, datetime.now(timezone.utc))
                
                # Ask model what to do
                action, confidence = await self.make_decision(
                    {'mint': position.mint, 'symbol': position.symbol, 'market_cap': mc, 'score': 50},
                    [position]
                )
                
                if action.startswith("SELL"):
                    await self.execute_sell(position, action)
            else:
                if position.time_held_min > 10:
                    print(f"⚠️  {position.symbol}: No price data, assuming rug")
                    await self.execute_sell(position, "SELL_100")
    
    def print_status(self):
        """Print dashboard"""
        os.system('cls' if os.name == 'nt' else 'clear')
        
        print("=" * 100)
        print("🤖 AUTONOMOUS TRADER - LIVE DASHBOARD".center(100))
        print("=" * 100)
        
        # PnL
        total_pnl = self.bankroll - self.initial_bankroll
        pnl_pct = (total_pnl / self.initial_bankroll) * 100
        
        print(f"\n💰 Bankroll: ${self.bankroll:,.2f} (started with ${self.initial_bankroll:,.2f})")
        print(f"📊 Total PnL: ${total_pnl:+,.2f} ({pnl_pct:+.1f}%)")
        
        if self.total_trades > 0:
            win_rate = (self.winning_trades / self.total_trades) * 100
            print(f"📈 Win Rate: {win_rate:.1f}% ({self.winning_trades}/{self.total_trades})")
        
        # Open positions
        open_pos = [p for p in self.positions if p.is_open()]
        
        print(f"\n" + "=" * 100)
        print(f"OPEN POSITIONS ({len(open_pos)}/{self.max_positions}):")
        print("-" * 100)
        
        if open_pos:
            for i, pos in enumerate(open_pos, 1):
                emoji = "📈" if pos.pnl_pct > 0 else "📉"
                print(f"{i}. {emoji} {pos.symbol}")
                print(f"   Entry MC: ${pos.entry_mc:,.0f} → Current: ${pos.current_mc:,.0f}")
                print(f"   PnL: ${pos.pnl_usd:+.2f} ({pos.pnl_pct:+.1f}%) | Held: {pos.time_held_min:.1f} min")
                print(f"   Verify: https://dexscreener.com/solana/{pos.mint}")
                print()
        else:
            print("  No open positions. Waiting for ML model to find opportunities...")
        
        # Recent trades
        print("=" * 100)
        print("RECENT TRADES (Last 5):")
        print("-" * 100)
        
        if self.closed_trades:
            for trade in self.closed_trades[-5:]:
                emoji = "✅" if trade['pnl_pct'] > 0 else "❌"
                print(f"  {emoji} {trade['symbol']}: {trade['pnl_pct']:+.1f}% (${trade['pnl_usd']:+.2f})")
        else:
            print("  No closed trades yet")
        
        print("\n" + "=" * 100)
        print("⏸️  Press Ctrl+C to stop")
        print("=" * 100)
    
    async def run(self):
        """Main loop"""
        print("\n" + "=" * 80)
        print("🤖 AUTONOMOUS TRADER STARTING")
        print("=" * 80)
        print(f"   Model: {self.agent.model_id}")
        print(f"   Mode: ML decides everything")
        print("=" * 80)
        print()
        
        update_counter = 0
        
        try:
            while True:
                # Fetch new tokens
                new_tokens = await self.fetch_new_tokens()
                
                # Evaluate each token
                for token in new_tokens:
                    mint = token['mint']
                    existing_positions = [p for p in self.positions if p.mint == mint and p.is_open()]
                    
                    action, confidence = await self.make_decision(token, existing_positions)
                    
                    if action == "BUY" and confidence > 0.5:
                        await self.execute_buy(token)
                
                # Update positions
                await self.update_positions()
                
                # Show dashboard every 3 updates
                update_counter += 1
                if update_counter >= 3:
                    self.print_status()
                    update_counter = 0
                
                await asyncio.sleep(5)
                
        except KeyboardInterrupt:
            print("\n⏸️  Stopping...")
        finally:
            await self.close()
            print(f"\n📊 Final Stats:")
            print(f"   Bankroll: ${self.bankroll:,.2f}")
            print(f"   PnL: ${self.bankroll - self.initial_bankroll:+,.2f}")
            if self.total_trades > 0:
                print(f"   Trades: {self.total_trades} ({self.winning_trades} wins)")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-id', type=str, required=True)
    parser.add_argument('--bankroll', type=float, default=None)
    args = parser.parse_args()
    
    model_path = f"./models/{args.model_id}"
    trader = AutonomousTrader(model_path, args.bankroll)
    asyncio.run(trader.run())

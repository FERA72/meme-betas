# test_dashboard_with_real_data.py
"""
TEST THE DASHBOARD WITH REAL TRENDING TOKENS

This simulates the full system WITHOUT needing Helius webhooks.
Uses REAL trending tokens from DexScreener with LIVE prices!

Perfect for testing and seeing your system work before going live!
"""

import asyncio
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))

# Import components
from data_sources.dexscreener_client import DexScreenerClient
from data_sources.birdeye_client import BirdEyeClient
from data_pipeline_v2.observation_tracker import ObservationTracker
from live_engine.dashboard import Dashboard

load_dotenv()


class TestAdapter:
    """Simulates trading for dashboard testing"""
    
    def __init__(self, tracker):
        self.tracker = tracker
        self.start_time = datetime.now()
        self.initial_bankroll = 1000.0
        self.bankroll = 1000.0
        self.positions = {}
        self.closed_trades = []
        self.realized_pnl = 0.0
    
    def get_stats(self):
        """Get stats for dashboard"""
        # Calculate position values
        position_value = sum(
            pos['amount_usd'] * (1 + pos['pnl_pct'] / 100)
            for pos in self.positions.values()
        )
        
        # Calculate cash
        invested = sum(pos['amount_usd'] for pos in self.positions.values())
        cash = self.bankroll - invested
        
        # Calculate equity
        equity = cash + position_value
        unrealized_pnl = position_value - invested
        
        # Trade stats
        total_trades = len(self.closed_trades)
        winning_trades = sum(1 for t in self.closed_trades if t['pnl_pct'] > 0)
        losing_trades = total_trades - winning_trades
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        # Observation stats
        tracker_stats = self.tracker.get_stats()
        
        return {
            'cash': cash,
            'bankroll': self.bankroll,
            'position_value': position_value,
            'equity': equity,
            'realized_pnl': self.realized_pnl,
            'unrealized_pnl': unrealized_pnl,
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'tokens_observed': tracker_stats['total_observed'],
            'tokens_graduated': tracker_stats['total_graduated'],
            'tokens_entered': tracker_stats['total_entered'],
            'tokens_rejected': tracker_stats['total_rejected'],
            'currently_observing': tracker_stats['currently_observing']
        }
    
    def get_positions(self):
        """Get open positions for dashboard"""
        return list(self.positions.values())
    
    def get_recent_trades(self):
        """Get closed trades for dashboard"""
        return self.closed_trades[-20:]  # Last 20


class TestDashboard(Dashboard):
    """Enhanced test dashboard"""
    
    def __init__(self, adapter):
        super().__init__(adapter, None)
        self.adapter = adapter
    
    def display(self):
        """Custom display with observation tracking"""
        self.clear_screen()
        
        stats = self.engine.get_stats()
        positions = self.engine.get_positions()
        recent_trades = self.engine.get_recent_trades()
        
        runtime = (datetime.now() - self.start_time).total_seconds() / 60
        
        print("=" * 100)
        print("🧪 TESTING DASHBOARD WITH REAL DATA".center(100))
        print("=" * 100)
        print()
        
        # Observation stats
        print("👁️  OBSERVATION SYSTEM (REAL DATA):")
        print(f"   Tokens Detected: {stats.get('tokens_observed', 0)}")
        print(f"   Currently Watching: {stats.get('currently_observing', 0)} tokens")
        print(f"   Graduated: {stats.get('tokens_graduated', 0)}")
        print(f"   ✅ Entered: {stats.get('tokens_entered', 0)} | ❌ Rejected: {stats.get('tokens_rejected', 0)}")
        
        total_seen = stats.get('tokens_observed', 1)
        entered = stats.get('tokens_entered', 0)
        filter_rate = ((total_seen - entered) / total_seen * 100) if total_seen > 0 else 0
        print(f"   🎯 Filter Rate: {filter_rate:.1f}%")
        print()
        
        # Bankroll
        cash = stats.get('cash', self.initial_bankroll)
        equity = stats.get('equity', cash)
        total_pnl = equity - self.initial_bankroll
        pnl_pct = (total_pnl / self.initial_bankroll * 100) if self.initial_bankroll else 0
        
        print(f"💰 CASH: ${self.format_number(cash)}")
        print(f"🏦 EQUITY: ${self.format_number(equity)}")
        print(f"📊 PnL: {self.format_money(total_pnl)} = {self.format_percent(pnl_pct)}")
        print(f"⏱️  Runtime: {runtime:.1f} min | 📋 Trades: {stats['total_trades']}")
        print()
        
        # Win rate
        win_rate_color = "\033[92m" if stats['win_rate'] >= 50 else "\033[91m"
        print(f"📈 Win Rate: {win_rate_color}{stats['win_rate']:.1f}%\033[0m "
              f"({stats['winning_trades']} wins / {stats['losing_trades']} losses)")
        print()
        
        # Observations
        observations = []
        for mint, obs in self.adapter.tracker.observations.items():
            if obs.is_observing:
                observations.append({
                    'symbol': obs.symbol or mint[:8],
                    'trust_score': obs.current_trust_score,
                    'graduated': obs.has_graduated,
                    'signals': len(obs.trust_signals),
                    'ready': obs.is_ready_to_enter()
                })
        
        if observations:
            print("=" * 100)
            print(f"👀 WATCHING TOKENS ({len(observations)} active):")
            print("-" * 100)
            
            for i, obs in enumerate(observations[:10], 1):
                grad_emoji = "🎓" if obs['graduated'] else "⏳"
                ready_emoji = "🚀 READY!" if obs['ready'] else ""
                print(f"{i}) {grad_emoji} {obs['symbol']} - Trust: {obs['trust_score']:.1f}/100 | Signals: {obs['signals']} {ready_emoji}")
            print()
        
        # Positions
        print("=" * 100)
        print(f"💼 OPEN TRADES ({len(positions)}):")
        print("-" * 100)
        
        if positions:
            for i, pos in enumerate(positions, 1):
                indicator = "📈" if pos['pnl_pct'] > 0 else "📉"
                print(f"{i}) {indicator} {pos['symbol']} | Trust: {pos.get('trust_score', 0):.1f}/100")
                print(f"   PnL: {self.format_percent(pos['pnl_pct'])} = {self.format_money(pos['pnl_usd'])}")
                print(f"   Holding: {pos['hold_minutes']:.1f} min")
                print()
        else:
            print("  No positions yet - observing tokens...")
        print()
        
        # Recent trades
        if recent_trades:
            print("=" * 100)
            print("🎯 RECENT TRADES:")
            print("-" * 100)
            
            for i, trade in enumerate(recent_trades[-5:], 1):
                emoji = "✅" if trade['pnl_pct'] > 0 else "❌"
                print(f"{i}) {emoji} {trade['symbol']} - {self.format_percent(trade['pnl_pct'])}")
            print()
        
        print("=" * 100)
        print("💡 Dashboard updates every 2 seconds | Press Ctrl+C to stop")
        print("=" * 100)


async def main():
    """Run the test"""
    print()
    print("=" * 100)
    print("🧪 TESTING DASHBOARD WITH REAL TRENDING TOKENS".center(100))
    print("=" * 100)
    print()
    print("This test will:")
    print("  1. Fetch REAL trending tokens from DexScreener")
    print("  2. Start observing them (they already have pools)")
    print("  3. Build trust scores using LIVE data")
    print("  4. Show everything on the dashboard")
    print()
    print("No webhooks needed - just REAL market data!")
    print()
    print("=" * 100)
    print()
    
    # Initialize clients
    print("🔌 Connecting to APIs...")
    dex_client = DexScreenerClient()
    birdeye_client = BirdEyeClient(api_key=os.getenv('BIRDEYE_API_KEY', 'ee063c7ec72c40e6bd99caa112da802a'))
    
    # Create tracker with fast checking
    print("🔍 Initializing observation tracker...")
    tracker = ObservationTracker(
        dexscreener_client=dex_client,
        birdeye_client=birdeye_client,
        check_interval_seconds=10,  # Fast for testing
        max_concurrent_observations=20
    )
    
    # Create adapter and dashboard
    adapter = TestAdapter(tracker)
    dashboard = TestDashboard(adapter)
    
    # Fetch trending tokens
    print("📊 Fetching trending Solana tokens...")
    try:
        trending = await dex_client.get_trending_tokens('solana')
        
        if not trending:
            print("❌ Could not fetch trending tokens")
            return
        
        print(f"✅ Found {len(trending)} trending tokens")
        print()
        
        # Add first 5 to tracker
        print("👁️  Starting to observe tokens...")
        for token in trending[:5]:
            base_token = token.get('baseToken', {})
            mint = base_token.get('address')
            symbol = base_token.get('symbol', 'UNKNOWN')
            
            if mint:
                print(f"  Adding: {symbol}")
                await tracker.add_token(mint, {'symbol': symbol})
        
        print()
        print("✅ Observation started!")
        print()
        input("Press ENTER to start the dashboard...")
        print()
        
        # Run dashboard loop
        try:
            while True:
                dashboard.display()
                await asyncio.sleep(2)
        
        except KeyboardInterrupt:
            print("\n\n🛑 Test stopped")
            print()
            tracker.log_stats()
    
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Stopped")

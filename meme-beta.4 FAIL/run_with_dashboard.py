# run_with_dashboard.py
"""
Smart Real-time Pipeline WITH Live Dashboard UI

This combines:
- NEW smart pipeline (observation + trust scores)
- Your existing dashboard UI (visual stats)
- REAL simulations on LIVE market data

You'll see EVERYTHING:
- Tokens being observed
- Trust scores building
- ML decisions in real-time
- Live PnL on actual market prices
"""

import asyncio
import os
from datetime import datetime
from dotenv import load_dotenv

# Use the SMART pipeline (V2 with observation)
from data_pipeline_v2.smart_realtime_pipeline import SmartRealtimePipeline

# Use your existing dashboard
from live_engine.dashboard import Dashboard

load_dotenv()


class SmartDashboardAdapter:
    """Adapts smart pipeline data to dashboard format"""
    
    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.start_time = datetime.now()
        self.initial_bankroll = 1000.0  # REPLACE_ME: Starting capital
        self.bankroll = 1000.0  # REPLACE_ME
        self.realized_pnl = 0.0
        
    def get_stats(self):
        """Get stats in dashboard format"""
        stats = self.pipeline.get_stats()
        
        # Calculate position value from active simulations
        position_value = 0.0
        for sim in self.pipeline.active_simulations.values():
            entry_size = sim.get('position_size_usd', 50.0)
            current_pnl_pct = sim.get('current_pnl_pct', 0.0)
            position_value += entry_size * (1 + current_pnl_pct / 100)
        
        # Calculate cash (capital not in positions)
        total_invested = sum(
            sim.get('position_size_usd', 50.0)
            for sim in self.pipeline.active_simulations.values()
        )
        cash = self.bankroll - total_invested
        
        # Calculate equity
        equity = cash + position_value
        
        # Calculate unrealized PnL
        unrealized_pnl = position_value - total_invested
        
        # Get trade stats from ML agent
        total_trades = self.pipeline.ml_agent.trades_learned
        
        # Count wins/losses from experience buffer
        winning_trades = 0
        for exp in self.pipeline.ml_agent.experience_buffer:
            if exp.get('pnl_pct', 0) > 0:
                winning_trades += 1
        
        losing_trades = total_trades - winning_trades
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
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
            # Add observation stats
            'tokens_observed': stats['total_observed'],
            'tokens_graduated': stats['total_graduated'],
            'tokens_entered': stats['total_entered'],
            'tokens_rejected': stats['total_rejected'],
            'currently_observing': stats['currently_observing']
        }
    
    def get_positions(self):
        """Get open positions in dashboard format"""
        positions = []
        
        for mint, sim in self.pipeline.active_simulations.items():
            # Calculate how long we've been holding
            hold_seconds = (datetime.now() - sim['start_time']).total_seconds()
            hold_minutes = hold_seconds / 60
            
            # Calculate PnL in USD
            entry_size = sim['position_size_usd']
            pnl_pct = sim.get('current_pnl_pct', 0.0)
            pnl_usd = entry_size * pnl_pct / 100
            
            positions.append({
                'symbol': sim.get('symbol', mint[:8]),
                'amount_usd': entry_size,
                'pnl_pct': pnl_pct,
                'pnl_usd': pnl_usd,
                'hold_minutes': hold_minutes,
                'mint': mint,
                'trust_score': sim.get('trust_score', 0),
                'entry_price': sim['entry_price'],
                'current_price': sim.get('current_price', sim['entry_price'])
            })
        
        return positions
    
    def get_recent_trades(self):
        """Get recent closed trades from ML experience buffer"""
        trades = []
        
        # Get last 20 trades from experience buffer
        for exp in self.pipeline.ml_agent.experience_buffer[-20:]:
            entry_state = exp.get('entry_state', {})
            features = exp.get('features', {})
            
            trades.append({
                'symbol': features.get('symbol', 'UNKNOWN'),
                'mint': features.get('mint', ''),
                'entry_price': exp.get('entry_price', 0),
                'exit_price': exp.get('exit_price', 0),
                'pnl_pct': exp.get('pnl_pct', 0),
                'pnl_usd': 50.0 * exp.get('pnl_pct', 0) / 100,  # REPLACE_ME: position size
                'reason': exp.get('exit_reason', 'unknown'),
                'trust_score': exp.get('trust_score', 0)
            })
        
        return trades
    
    def get_observations(self):
        """Get currently observed tokens"""
        observations = []
        
        for mint, obs in self.pipeline.observation_tracker.observations.items():
            if obs.is_observing:
                observations.append({
                    'mint': mint,
                    'symbol': obs.symbol or mint[:8],
                    'trust_score': obs.current_trust_score,
                    'graduated': obs.has_graduated,
                    'signals': len(obs.trust_signals),
                    'ready': obs.is_ready_to_enter()
                })
        
        return observations


class EnhancedDashboard(Dashboard):
    """Enhanced dashboard that shows observation data"""
    
    def __init__(self, adapter, scanner):
        super().__init__(adapter, scanner)
        self.adapter = adapter
    
    def display(self):
        """Render the enhanced dashboard with observation tracking"""
        self.clear_screen()
        
        # Get data
        stats = self.engine.get_stats()
        positions = self.engine.get_positions()
        recent_trades = self.engine.get_recent_trades()
        
        runtime = (datetime.now() - self.start_time).total_seconds() / 60
        
        print("=" * 100)
        print("🧠 SMART TRADING SYSTEM - LIVE DASHBOARD".center(100))
        print("=" * 100)
        print()
        
        # === OBSERVATION STATS (NEW!) ===
        print("👁️  OBSERVATION SYSTEM:")
        print(f"   Mints Detected: {stats.get('tokens_observed', 0)}")
        print(f"   Currently Watching: {stats.get('currently_observing', 0)} tokens")
        print(f"   Graduated to DEX: {stats.get('tokens_graduated', 0)}")
        print(f"   ✅ Entered: {stats.get('tokens_entered', 0)} | ❌ Rejected: {stats.get('tokens_rejected', 0)}")
        
        # Calculate filter rate
        total_seen = stats.get('tokens_observed', 1)
        entered = stats.get('tokens_entered', 0)
        filter_rate = ((total_seen - entered) / total_seen * 100) if total_seen > 0 else 0
        print(f"   🎯 Filter Rate: {filter_rate:.1f}% (rejecting garbage!)")
        print()
        
        # === BANKROLL & PnL ===
        cash = stats.get('cash', stats.get('bankroll', 0.0))
        invested = stats.get('position_value', 0.0)
        equity = stats.get('equity', cash + invested)
        total_pnl = equity - self.initial_bankroll
        pnl_pct = (total_pnl / self.initial_bankroll) * 100 if self.initial_bankroll else 0.0
        realized_pnl = stats.get('realized_pnl', 0.0)
        unrealized_pnl = stats.get('unrealized_pnl', total_pnl - realized_pnl)
        
        print(f"💰 CURRENT CASH: ${self.format_number(cash)}")
        print(f"📦 INVESTED IN POSITIONS: ${self.format_number(invested)}")
        print(f"🏦 TOTAL EQUITY: ${self.format_number(equity)} (started with ${self.format_number(self.initial_bankroll)})")
        print(f"📊 YOUR PROFIT/LOSS: {self.format_money(total_pnl)} = {self.format_percent(pnl_pct)}")
        print(f"   Realized: {self.format_money(realized_pnl)} | Unrealized: {self.format_money(unrealized_pnl)}")
        print(f"⏱️  Runtime: {runtime:.1f} min  |  📋 Total Trades: {stats['total_trades']}")
        print()
        
        # === WIN RATE STATS ===
        win_rate_color = "\033[92m" if stats['win_rate'] >= 50 else "\033[91m"
        print(f"📈 Win Rate: {win_rate_color}{stats['win_rate']:.1f}%\033[0m  "
              f"({stats['winning_trades']} wins / {stats['losing_trades']} losses)")
        print()
        
        # === CURRENTLY OBSERVING (NEW!) ===
        observations = self.adapter.get_observations()
        if observations:
            print("=" * 100)
            print(f"👀 WATCHING TOKENS ({len(observations)} active):")
            print("-" * 100)
            
            for i, obs in enumerate(observations[:10], 1):  # Show top 10
                grad_emoji = "🎓" if obs['graduated'] else "⏳"
                ready_emoji = "🚀 READY!" if obs['ready'] else ""
                
                print(f"{i}) {grad_emoji} {obs['symbol']} - Trust: {obs['trust_score']:.1f}/100 | Signals: {obs['signals']} {ready_emoji}")
            
            if len(observations) > 10:
                print(f"   ... and {len(observations) - 10} more")
            print()
        
        # === OPEN POSITIONS ===
        print("=" * 100)
        print(f"💼 OPEN TRADES ({len(positions)} active) - REAL-TIME PnL ON LIVE PRICES:")
        print("-" * 100)
        
        if positions:
            print("THE GREEN/RED NUMBERS = YOUR ACTUAL PROFIT/LOSS UPDATING LIVE!")
            print()
            for i, pos in enumerate(positions, 1):
                profit_indicator = "📈" if pos['pnl_pct'] > 0 else "📉"
                current_value = pos['amount_usd'] * (1 + pos['pnl_pct'] / 100)
                
                print(f"{i}) {profit_indicator} {pos['symbol']} | Trust Score: {pos.get('trust_score', 0):.1f}/100")
                print(f"   💵 Entry: ${pos.get('entry_price', 0):.8f} → Now: ${pos.get('current_price', 0):.8f}")
                print(f"   💼 Invested: ${self.format_number(pos['amount_usd'])} → Worth: ${self.format_number(current_value)}")
                print(f"   📈 Live PnL: {self.format_percent(pos['pnl_pct'])} = {self.format_money(pos['pnl_usd'])}")
                print(f"   ⏱️  Holding: {pos['hold_minutes']:.1f} min")
                print(f"   🔗 Live Chart: https://dexscreener.com/solana/{pos['mint']}")
                print()
        else:
            print("  No open positions - System is observing tokens...")
            print("  Waiting for high-trust-score tokens to enter!")
        print()
        
        # === RECENT CLOSED TRADES ===
        print("=" * 100)
        print("🎯 TOP 5 BIGGEST WINS/LOSSES:")
        print("-" * 100)
        
        if recent_trades:
            # Sort by absolute PnL to get biggest movers
            sorted_trades = sorted(recent_trades, key=lambda t: abs(t['pnl_pct']), reverse=True)
            
            for i, trade in enumerate(sorted_trades[:5], 1):
                result_emoji = "✅ WIN" if trade['pnl_pct'] > 0 else "❌ LOSS"
                
                if trade['pnl_pct'] >= 50:
                    result_emoji = "🚀 HUGE WIN"
                elif trade['pnl_pct'] >= 20:
                    result_emoji = "💎 BIG WIN"
                elif trade['pnl_pct'] <= -20:
                    result_emoji = "💀 BIG LOSS"
                
                print(f"{i}) {result_emoji} - {trade['symbol']} | Trust Score: {trade.get('trust_score', 0):.1f}/100")
                print(f"   Entry: ${trade['entry_price']:.8f} → Exit: ${trade.get('exit_price', 0):.8f}")
                print(f"   Result: {self.format_percent(trade['pnl_pct'])} = {self.format_money(trade['pnl_usd'])}")
                print(f"   Exit Reason: {trade.get('reason', 'N/A')}")
                print(f"   🔗 Chart: https://dexscreener.com/solana/{trade.get('mint', '')}")
                print()
        else:
            print("  No closed trades yet - waiting for first entry...")
        print()
        
        print("=" * 100)
        print("💡 This dashboard updates every 2 seconds with REAL market data!")
        print("⏸️  Press Ctrl+C to stop and see final statistics")
        print("=" * 100)


class SmartPipelineWithDashboard:
    """Combined smart pipeline + dashboard"""
    
    def __init__(self):
        # Initialize SMART pipeline (V2 with observation)
        self.pipeline = SmartRealtimePipeline(
            birdeye_api_key=os.getenv('BIRDEYE_API_KEY', 'ee063c7ec72c40e6bd99caa112da802a'),
            webhook_port=int(os.getenv('WEBHOOK_PORT', '8080')),
            min_liq_usd=float(os.getenv('MIN_LIQ_USD', '3000')),
            max_top_holder_pct=float(os.getenv('MAX_TOP_HOLDER_PCT', '0.60')),
            observation_minutes=int(os.getenv('OBSERVATION_MINUTES', '30')),
            min_trust_score=float(os.getenv('MIN_TRUST_SCORE', '70')),
            ml_model_path=os.getenv('ML_MODEL_PATH', None)
        )
        
        # Create adapter
        self.adapter = SmartDashboardAdapter(self.pipeline)
        
        # Create enhanced dashboard
        self.dashboard = EnhancedDashboard(self.adapter, None)
        
        # Dashboard update task
        self.dashboard_task = None
    
    async def update_dashboard_loop(self):
        """Update dashboard every 2 seconds"""
        while True:
            try:
                self.dashboard.display()
                await asyncio.sleep(2)
            except KeyboardInterrupt:
                break
            except Exception as e:
                # Don't spam errors
                await asyncio.sleep(2)
    
    async def start(self):
        """Start both pipeline and dashboard"""
        print()
        print("=" * 100)
        print("🧠 SMART TRADING SYSTEM WITH LIVE DASHBOARD".center(100))
        print("=" * 100)
        print()
        print("This system:")
        print("  1. Detects new token mints (via Helius webhooks)")
        print("  2. OBSERVES them for graduation signals")
        print("  3. Builds TRUST SCORES over time")
        print("  4. Only ENTERS when trust is high (70+/100)")
        print("  5. Simulates trades with REAL LIVE prices from DexScreener")
        print("  6. Shows EVERYTHING on the dashboard updating every 2 seconds")
        print()
        print("=" * 100)
        print()
        input("Press ENTER to start the dashboard... ")
        
        # Start dashboard updates
        self.dashboard_task = asyncio.create_task(self.update_dashboard_loop())
        
        # Start pipeline (runs forever)
        try:
            await self.pipeline.start()
        except KeyboardInterrupt:
            print("\n\n🛑 Shutting down...")
            if self.dashboard_task:
                self.dashboard_task.cancel()
            self.pipeline.log_stats()
            print("✅ System stopped")


async def main():
    """Main entry point"""
    system = SmartPipelineWithDashboard()
    await system.start()


if __name__ == "__main__":
    asyncio.run(main())

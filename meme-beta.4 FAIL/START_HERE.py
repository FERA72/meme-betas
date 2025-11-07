# START_HERE.py - FIXED FOR REAL DATA
"""
🚀 MAIN SYSTEM - Works with REAL Helius webhooks and REAL tokens

NO FAKE DATA. REAL SHIT ONLY.

Usage:
    python START_HERE.py
"""

import asyncio
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from data_pipeline.realtime_pipeline import RealtimePipeline
from live_engine.dashboard import Dashboard
import logging

load_dotenv()

# More verbose logging to see what's happening
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RealTimeSystem:
    """Complete system with REAL data"""
    
    def __init__(self):
        self.bankroll = 50.0
        self.initial_bankroll = 50.0
        
        # Initialize pipeline
        self.pipeline = RealtimePipeline(
            birdeye_api_key=os.getenv('BIRDEYE_API_KEY', 'ee063c7ec72c40e6bd99caa112da802a'),
            webhook_port=int(os.getenv('WEBHOOK_PORT', '8080')),
            min_liq_usd=float(os.getenv('MIN_LIQ_USD', '3000')),
            max_top_holder_pct=float(os.getenv('MAX_TOP_HOLDER_PCT', '0.60')),
            ml_model_path=os.getenv('ML_MODEL_PATH', None)
        )
        
        # Dashboard
        self.dashboard = Dashboard(self, None)
        self.start_time = datetime.now()
    
    def get_stats(self):
        """Stats for dashboard"""
        stats = self.pipeline.get_stats()
        
        position_value = 0.0
        for sim in self.pipeline.active_simulations.values():
            entry_value = sim.get('position_size_usd', 0)
            pnl_pct = sim.get('current_pnl_pct', 0)
            current_value = entry_value * (1 + pnl_pct / 100)
            position_value += current_value
        
        invested = sum(sim.get('position_size_usd', 0) for sim in self.pipeline.active_simulations.values())
        cash = self.initial_bankroll - invested
        equity = cash + position_value
        
        realized_pnl = 0.0
        for exp in self.pipeline.ml_agent.experience_buffer:
            trade_pnl = 50.0 * exp.get('pnl_pct', 0) / 100
            realized_pnl += trade_pnl
        
        unrealized_pnl = position_value - invested
        total_trades = len(self.pipeline.ml_agent.experience_buffer)
        winning_trades = sum(1 for exp in self.pipeline.ml_agent.experience_buffer if exp.get('pnl_pct', 0) > 0)
        losing_trades = total_trades - winning_trades
        win_rate = (winning_trades / max(1, total_trades)) * 100
        
        return {
            'cash': cash,
            'bankroll': self.bankroll,
            'position_value': position_value,
            'equity': equity,
            'realized_pnl': realized_pnl,
            'unrealized_pnl': unrealized_pnl,
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate
        }
    
    def get_positions(self):
        """Open positions"""
        positions = []
        for mint, sim in self.pipeline.active_simulations.items():
            hold_seconds = (datetime.now(timezone.utc) - sim['start_time']).total_seconds()
            positions.append({
                'symbol': sim.get('symbol', mint[:8]),
                'amount_usd': sim.get('position_size_usd', 50.0),
                'pnl_pct': sim.get('current_pnl_pct', 0),
                'pnl_usd': sim.get('position_size_usd', 50.0) * sim.get('current_pnl_pct', 0) / 100,
                'hold_minutes': hold_seconds / 60,
                'mint': mint
            })
        return positions
    
    def get_recent_trades(self):
        """Closed trades"""
        trades = []
        for exp in self.pipeline.ml_agent.experience_buffer[-20:]:
            entry_state = exp.get('entry_state', {})
            trades.append({
                'symbol': entry_state.get('symbol', 'UNKNOWN'),
                'mint': entry_state.get('mint', ''),
                'entry_price': exp.get('entry_price', 0),
                'exit_price': exp.get('exit_price', 0),
                'pnl_pct': exp.get('pnl_pct', 0),
                'pnl_usd': 50.0 * exp.get('pnl_pct', 0) / 100,
                'reason': exp.get('exit_reason', 'unknown')
            })
        return trades
    
    @property
    def positions(self):
        """Positions dict for dashboard"""
        result = {}
        for mint, sim in self.pipeline.active_simulations.items():
            result[mint] = {
                'symbol': sim.get('symbol', mint[:8]),
                'token_data': {
                    'source': 'realtime_pipeline',
                    'pair_address': sim.get('features', {}).get('pair_address', mint)
                }
            }
        return result
    
    async def update_dashboard_loop(self):
        """Update dashboard"""
        while True:
            try:
                self.dashboard.display()
                await asyncio.sleep(2)
            except KeyboardInterrupt:
                break
            except:
                await asyncio.sleep(2)
    
    async def log_status_loop(self):
        """Log system status every 30 seconds"""
        while True:
            await asyncio.sleep(30)
            stats = self.pipeline.get_stats()
            logger.info("="*60)
            logger.info("📊 SYSTEM STATUS")
            logger.info(f"   Mints detected: {stats['total_mints_detected']}")
            logger.info(f"   Pools found: {stats['total_pools_found']}")
            logger.info(f"   Passed safety: {stats['total_passed_safety']}")
            logger.info(f"   ML approved: {stats['total_ml_approved']}")
            logger.info(f"   Simulations: {stats['total_simulations_started']}")
            logger.info(f"   ML trades learned: {stats['ml_trades_learned']}")
            logger.info("="*60)
    
    async def start(self):
        """Start system"""
        print("="*80)
        print("🚀 REAL-TIME TRADING SYSTEM - REAL DATA ONLY")
        print("="*80)
        print()
        print("✅ Helius webhooks (REAL token mints)")
        print("✅ Dexscreener pools (REAL liquidity)")
        print("✅ ML agent decisions (REAL trades)")
        print("✅ Live simulation (REAL prices)")
        print("✅ Dashboard UI")
        print()
        print("="*80)
        print()
        print("⚠️  IMPORTANT:")
        print("   1. Make sure ngrok is running")
        print("   2. Make sure Helius webhook is configured")
        print("   3. New tokens mint constantly - should see activity soon!")
        print()
        print(f"   Webhook URL: http://localhost:8080/webhook/mint")
        print(f"   ML Mode: {'AI' if not self.pipeline.ml_agent.bootstrap_mode else 'BOOTSTRAP'}")
        print()
        print("="*80)
        print()
        
        # Start tasks
        dashboard_task = asyncio.create_task(self.update_dashboard_loop())
        status_task = asyncio.create_task(self.log_status_loop())
        
        try:
            await self.pipeline.start()
        except KeyboardInterrupt:
            print("\n\n🛑 Shutting down...")
            dashboard_task.cancel()
            status_task.cancel()
            self.pipeline.log_stats()


async def main():
    system = RealTimeSystem()
    await system.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nGoodbye! 👋")

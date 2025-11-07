# complete_runner.py
import asyncio
import sys
from pathlib import Path
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
import os
from dotenv import load_dotenv
import argparse

sys.path.append(str(Path(__file__).parent))

from scanner.integrated_scanner import IntegratedScanner
from live_engine.trading_engine import TradingEngine
from live_engine.dashboard import Dashboard
from ml_agent.agent import MLAgent
from db.integration import DatabaseIntegration

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class CompleteTradingSystem:
    def __init__(
        self,
        bankroll: float = 10.0,
        mode: str = "simulate",
        model_id: Optional[str] = None
    ):
        self.bankroll = bankroll
        self.mode = mode
        self.model_id = model_id
        
        self.scanner = None
        self.trading_engine = None
        self.dashboard = None
        self.database = None
        self.agent = None
        
        self.running = False
        self.start_time = None
        
        self.total_scanned = 0
        self.total_forwarded = 0
        self.scan_rate = 0.0
        
    async def initialize(self):
        load_dotenv()
        
        helius_key = os.getenv('HELIUS_API_KEY')
        if not helius_key or helius_key == 'your_key_here':
            print("\n⚠️  ERROR: HELIUS_API_KEY not set!")
            print("   Edit .env file and add your Helius API key")
            print("   Get one from: https://helius.dev")
            sys.exit(1)
        
        print("=" * 80)
        print(f"🚀 INITIALIZING BETA.4 SYSTEM ({self.mode.upper()} MODE)")
        print("=" * 80)
        print()
        
        # Database (optional)
        print("📊 Connecting to database...")
        try:
            self.database = DatabaseIntegration()
            await self.database.connect()
            print("✅ Database connected")
        except Exception as e:
            print(f"⚠️  Database unavailable (running without persistence)")
            self.database = None
        
        # Scanner
        print("🔍 Initializing scanner...")
        self.scanner = IntegratedScanner()
        await self.scanner.initialize()
        print("✅ Scanner ready (PumpFun + Raydium fallback)")
        
        # Trading engine
        print("🤖 Initializing trading engine...")
        self.trading_engine = TradingEngine(
            bankroll=self.bankroll,
            mode=self.mode,
            database=self.database
        )
        await self.trading_engine.initialize()
        print(f"✅ Trading engine ready (${self.bankroll:.2f})")
        
        # ML agent (live mode only)
        if self.mode == "live":
            print("🧠 Loading ML agent...")
            self.agent = MLAgent()
            
            if self.model_id:
                model_path = Path(f"models/{self.model_id}.npz")
            else:
                models_dir = Path("models")
                if models_dir.exists():
                    model_files = sorted(models_dir.glob("agent_*.npz"))
                    if model_files:
                        model_path = model_files[-1]
                    else:
                        model_path = None
                else:
                    model_path = None
            
            if model_path and model_path.exists():
                self.agent.load(str(model_path))
                print(f"✅ Loaded model: {model_path.name}")
                self.trading_engine.set_agent(self.agent)
            else:
                print("⚠️  No trained model found, using fresh agent")
        
        # Dashboard
        print("🖥️  Initializing dashboard...")
        self.dashboard = Dashboard(
            trading_engine=self.trading_engine,
            scanner=self.scanner
        )
        # Link dashboard to engine for logging
        self.trading_engine.set_dashboard(self.dashboard)
        print("✅ Dashboard ready")
        
        print()
        print("=" * 80)
        print("✅ SYSTEM READY")
        print("=" * 80)
        print()
        
    async def run(self, hours: Optional[float] = None):
        await self.initialize()
        
        self.running = True
        self.start_time = datetime.now(timezone.utc)
        
        if hours:
            end_time = self.start_time + timedelta(hours=hours)
            print(f"⏰ Will run for {hours} hours")
            print(f"🛑 Will stop at: {end_time.strftime('%H:%M:%S')}")
        else:
            end_time = None
            print("♾️  Running continuously (press Ctrl+C to stop)")
        
        print()
        print("=" * 80)
        print("🎮 STARTING TRADING SYSTEM")
        print("=" * 80)
        print()
        
        self.dashboard.display()
        
        try:
            tasks = [
                self._scanner_loop(),
                self._decision_loop(),
                self._update_loop(),
                self._dashboard_loop(),
                self._stats_loop()
            ]
            
            if end_time:
                tasks.append(self._check_time_limit(end_time))
            
            await asyncio.gather(*tasks)
            
        except KeyboardInterrupt:
            print("\n\n⏸️  System stopped by user")
        except Exception as e:
            print(f"\n\n❌ System error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            await self.shutdown()
    
    async def _scanner_loop(self):
        logger.info("🔍 Scanner loop started")
        
        while self.running:
            try:
                new_tokens = await self.scanner.scan()
                
                if new_tokens:
                    logger.info(f"🔍 Scanner found {len(new_tokens)} new tokens")
                    
                    for token in new_tokens:
                        await self.trading_engine.add_token(token)
                    
                    self.total_scanned += len(new_tokens)
                
                await asyncio.sleep(10)
                
            except Exception as e:
                logger.error(f"Scanner error: {e}")
                await asyncio.sleep(30)
    
    async def _decision_loop(self):
        logger.info("🤖 Decision loop started")
        
        while self.running:
            try:
                await self.trading_engine.process_decisions()
                await asyncio.sleep(1)
                
            except Exception as e:
                logger.error(f"Decision error: {e}")
                await asyncio.sleep(5)
    
    async def _update_loop(self):
        """Update positions with real-time prices - CRITICAL FIX"""
        logger.info("📊 Update loop started")
        
        while self.running:
            try:
                # Update ALL positions with current prices
                for mint, position in list(self.trading_engine.positions.items()):
                    state = self.trading_engine.token_states.get(mint)
                    if not state:
                        continue
                    
                    current_price = state['current_price']
                    current_value = position['tokens'] * current_price
                    
                    # Update position data
                    position['current_price'] = current_price
                    position['current_value'] = current_value
                    
                    # Calculate PnL
                    pnl_usd = current_value - position['entry_amount_usd']
                    pnl_pct = (pnl_usd / position['entry_amount_usd']) * 100
                    position['current_pnl_usd'] = pnl_usd
                    position['current_pnl_pct'] = pnl_pct
                    
                    # Track peak
                    if current_value > position.get('peak_value', 0):
                        position['peak_price'] = current_price
                        position['peak_value'] = current_value
                    
                    # Calculate drawdown
                    peak_value = position.get('peak_value', current_value)
                    drawdown_pct = ((current_value - peak_value) / peak_value) * 100
                    position['drawdown_pct'] = drawdown_pct
                
                # Fetch fresh prices from market
                await self.trading_engine._fetch_real_prices()
                
                await asyncio.sleep(0.5)
                
            except Exception as e:
                logger.error(f"Update error: {e}")
                await asyncio.sleep(1)
    
    async def _dashboard_loop(self):
        logger.info("🖥️  Dashboard loop started")
        
        await asyncio.sleep(2)
        
        while self.running:
            try:
                self.dashboard.display()
                await asyncio.sleep(3)
                
            except Exception as e:
                logger.error(f"Dashboard error: {e}")
                await asyncio.sleep(5)
    
    async def _stats_loop(self):
        logger.info("📊 Stats loop started")
        
        while self.running:
            try:
                await asyncio.sleep(300)
                
                elapsed = datetime.now(timezone.utc) - self.start_time
                elapsed_min = elapsed.total_seconds() / 60.0
                
                if elapsed_min > 0:
                    self.scan_rate = self.total_scanned / elapsed_min
                
                stats = self.trading_engine.get_stats()
                
                print()
                print("=" * 80)
                print(f"📊 STATS (after {elapsed_min:.1f} minutes)")
                print("=" * 80)
                print(f"Scanner:")
                print(f"   Total scanned: {self.total_scanned}")
                print(f"   Scan rate: {self.scan_rate:.1f} tokens/min")
                print()
                print(f"Trading:")
                cash = stats.get('cash', stats['bankroll'])
                invested = stats.get('position_value', 0.0)
                equity = stats.get('equity', stats['bankroll'])
                print(f"   Cash: ${cash:.2f}")
                print(f"   Invested: ${invested:.2f}")
                print(f"   Equity: ${equity:.2f}")
                print(f"   Total PnL: ${stats['total_pnl']:+.2f}")
                print(f"   Realized PnL: ${stats.get('realized_pnl', 0.0):+.2f}")
                print(f"   Unrealized PnL: ${stats.get('unrealized_pnl', 0.0):+.2f}")
                print(f"   Total trades: {stats['total_trades']}")
                print(f"   Win rate: {stats['win_rate']:.1f}%")
                print(f"   Active positions: {stats['active_positions']}")
                print("=" * 80)
                print()
                
            except Exception as e:
                logger.error(f"Stats error: {e}")
    
    async def _check_time_limit(self, end_time: datetime):
        while self.running:
            await asyncio.sleep(10)
            
            if datetime.now(timezone.utc) >= end_time:
                logger.info("⏰ Time limit reached, stopping system")
                self.running = False
                break
    
    async def shutdown(self):
        print()
        print("=" * 80)
        print("🛑 SHUTTING DOWN SYSTEM")
        print("=" * 80)
        print()
        
        self.running = False
        
        # Close scanner session
        if self.scanner:
            try:
                await self.scanner.close()
                logger.info("Scanner session closed")
            except Exception as e:
                logger.error(f"Error closing scanner: {e}")
        
        # Get stats and positions
        stats = self.trading_engine.get_stats()
        positions = self.trading_engine.get_positions()
        
        # Calculate total value if all positions sold now
        cash = stats.get('cash', stats['bankroll'])
        open_positions_value = stats.get('position_value', 0.0)
        total_bankroll_if_sold = stats.get('equity', cash + open_positions_value)
        
        # Calculate total profit/loss
        initial_bankroll = self.bankroll
        total_profit_loss = total_bankroll_if_sold - initial_bankroll
        total_profit_loss_pct = (total_profit_loss / initial_bankroll) * 100
        
        print("📊 FINAL STATS:")
        print(f"   Total trades: {stats['total_trades']}")
        print(f"   Winning trades: {stats['winning_trades']}")
        print(f"   Losing trades: {stats['losing_trades']}")
        print(f"   Win rate: {stats['win_rate']:.1f}%")
        print()
        print(f"💰 BANKROLL BREAKDOWN:")
        print(f"   Started with: ${initial_bankroll:.2f}")
        print(f"   Available cash: ${cash:.2f}")
        print(f"   Open positions value: ${open_positions_value:.2f}")
        print(f"   ─────────────────────────────")
        print(f"   TOTAL IF ALL SOLD NOW: ${total_bankroll_if_sold:.2f}")
        print(f"   Total Profit/Loss: ${total_profit_loss:+.2f} ({total_profit_loss_pct:+.1f}%)")
        print(f"   Realized PnL: ${stats.get('realized_pnl', 0.0):+.2f}")
        print(f"   Unrealized PnL: ${stats.get('unrealized_pnl', 0.0):+.2f}")
        
        # Show individual open positions
        if positions:
            print()
            print(f"📋 OPEN POSITIONS ({len(positions)}):")
            for i, pos in enumerate(positions, 1):
                current_value = pos['amount_usd'] * (1 + pos['pnl_pct'] / 100)
                print(f"   {i}) {pos['symbol']}: ${pos['amount_usd']:.2f} → ${current_value:.2f} ({pos['pnl_pct']:+.1f}%)")
        
        print()
        
        # Save ML agent
        agent = self.trading_engine.agent
        model_filename = f"ml_agent_{datetime.now().strftime('%Y%m%d_%H%M%S')}.npz"
        model_path = Path("models") / model_filename
        Path("models").mkdir(exist_ok=True)
        agent.save(str(model_path))
        
        if self.database:
            try:
                await self.database.close()
                print("📊 Database connection closed")
            except Exception as e:
                logger.error(f"Error closing database: {e}")
        
        print()
        print("✅ Shutdown complete!")
        print()
        
        if self.mode == "simulate":
            print("🎯 Next Steps:")
            print("   1. Train ML model:")
            print("      python training/train_from_db.py --days 1")
            print("   2. Run live trading:")
            print("      python complete_runner.py --mode live")


async def main():
    parser = argparse.ArgumentParser(description='Beta.4 Complete Trading System')
    
    parser.add_argument(
        '--mode',
        type=str,
        default='simulate',
        choices=['simulate', 'live'],
        help='Run mode: simulate or live'
    )
    
    parser.add_argument(
        '--hours',
        type=float,
        default=None,
        help='Hours to run (default: continuous)'
    )
    
    parser.add_argument(
        '--bankroll',
        type=float,
        default=10.0,
        help='Starting capital in USD'
    )
    
    parser.add_argument(
        '--model-id',
        type=str,
        default=None,
        help='Model ID to load'
    )
    
    args = parser.parse_args()
    
    system = CompleteTradingSystem(
        bankroll=args.bankroll,
        mode=args.mode,
        model_id=args.model_id
    )
    
    await system.run(hours=args.hours)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

# run_live_scanner.py
"""
LIVE SCANNER RUNNER - Fixed version

This uses the NEW active scanner that finds ALIVE tokens
and IMMEDIATELY EVALUATES them instead of just "watching"

HOW TO RUN:
1. Make sure your .env file has:
   - BIRDEYE_API_KEY=your_key_here
   - HELIUS_API_KEY=your_key_here

2. Run: python run_live_scanner.py

3. Watch it find and evaluate tokens in real-time!
"""

import asyncio  # For async operations
import logging  # For logging
import sys  # For system
from pathlib import Path  # For paths
from dotenv import load_dotenv  # For .env

# Add project root to path
sys.path.append(str(Path(__file__).parent))

# Import our fixed components
from scanner.active_scanner import ActiveScanner
from live_engine.trading_engine_fixed import TradingEngine

# Setup logging with colors
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class SimpleRunner:
    """
    Simple runner that:
    1. Scans for alive tokens every 30 seconds - REPLACE ME for different interval
    2. Immediately evaluates each token
    3. Enters if criteria met
    4. Monitors and exits positions
    """
    
    def __init__(self, bankroll: float = 50.0, mode: str = "simulate"):
        """
        Initialize runner
        
        Args:
            bankroll: Starting capital - REPLACE ME with your amount
            mode: "simulate" or "live" - REPLACE ME based on what you want
        """
        self.scanner = ActiveScanner()
        self.trading_engine = TradingEngine(
            bankroll=bankroll,
            mode=mode,
            database=None  # No database for now
        )
        
        # Configuration
        self.scan_interval = 30  # Scan every 30 seconds - REPLACE ME
        self.is_running = False
        
        logger.info(f"✅ Runner initialized: ${bankroll} in {mode} mode")
    
    async def initialize(self):
        """Setup components"""
        await self.scanner.initialize()
        await self.trading_engine.initialize()
        logger.info("🚀 All components ready")
    
    async def close(self):
        """Cleanup"""
        await self.scanner.close()
        logger.info("👋 Shutdown complete")
    
    async def scan_and_trade(self):
        """
        One iteration:
        1. Scan for alive tokens
        2. Add them to trading engine (which evaluates immediately)
        3. Process any decisions (exits, etc.)
        """
        try:
            # 1. SCAN for alive tokens
            logger.info("\n" + "=" * 80)
            logger.info("🔍 SCANNING FOR ALIVE TOKENS...")
            logger.info("=" * 80)
            
            tokens = await self.scanner.scan()
            
            if tokens:
                logger.info(f"\n✅ Found {len(tokens)} alive tokens\n")
                
                # 2. ADD tokens to trading engine (evaluates immediately)
                for token in tokens:
                    await self.trading_engine.add_token(token)
                
                # Small delay between tokens
                await asyncio.sleep(1)
            else:
                logger.info("❌ No alive tokens found this scan\n")
            
            # 3. PROCESS decisions (check exits, update prices)
            await self.trading_engine.process_decisions()
            
            # 4. SHOW current status
            self._print_status()
        
        except Exception as e:
            logger.error(f"Error in scan cycle: {e}")
    
    def _print_status(self):
        """Print current trading status"""
        stats = self.trading_engine.get_stats()
        positions = self.trading_engine.get_positions()
        
        print("\n" + "=" * 80)
        print("📊 CURRENT STATUS")
        print("=" * 80)
        
        print(f"\n💰 CAPITAL:")
        cash = stats.get('cash', stats['bankroll'])
        invested = stats.get('position_value', 0.0)
        equity = stats.get('equity', stats['bankroll'])
        print(f"   Cash: ${cash:.2f}")
        print(f"   Invested: ${invested:.2f}")
        print(f"   Equity: ${equity:.2f}")
        print(f"   Total PnL: ${stats['total_pnl']:+.2f}")
        print(f"   Realized: ${stats.get('realized_pnl', 0.0):+.2f} | Unrealized: ${stats.get('unrealized_pnl', 0.0):+.2f}")
        
        print(f"\n📈 TRADES:")
        print(f"   Total: {stats['total_trades']}")
        print(f"   Wins: {stats['winning_trades']}")
        print(f"   Losses: {stats['losing_trades']}")
        print(f"   Win Rate: {stats['win_rate']:.1f}%")
        
        if positions:
            print(f"\n🎯 ACTIVE POSITIONS ({len(positions)}):")
            for pos in positions:
                emoji = "📈" if pos['pnl_pct'] > 0 else "📉"
                print(
                    f"   {emoji} {pos['symbol']}: "
                    f"{pos['pnl_pct']:+.1f}% (${pos['pnl_usd']:+.2f}) | "
                    f"Held: {pos['hold_minutes']:.1f}m"
                )
        else:
            print(f"\n🎯 ACTIVE POSITIONS: None")
        
        print("\n" + "=" * 80)
    
    async def run(self):
        """
        Main loop - runs forever until stopped
        
        Press Ctrl+C to stop
        """
        self.is_running = True
        
        print("\n" + "=" * 80)
        print("🚀 LIVE SCANNER STARTED")
        print("=" * 80)
        print(f"Mode: {self.trading_engine.mode.upper()}")
        print(f"Bankroll: ${self.trading_engine.bankroll:.2f}")
        print(f"Scan Interval: {self.scan_interval}s")
        print("\nPress Ctrl+C to stop")
        print("=" * 80 + "\n")
        
        try:
            while self.is_running:
                # Run one scan cycle
                await self.scan_and_trade()
                
                # Wait before next scan
                logger.info(f"\n⏳ Waiting {self.scan_interval}s until next scan...\n")
                await asyncio.sleep(self.scan_interval)
        
        except KeyboardInterrupt:
            print("\n\n⏸️  Stopping scanner...")
            self.is_running = False
        
        finally:
            # Final status
            self._print_status()
            
            # Show closed trades
            recent_trades = self.trading_engine.get_recent_trades(limit=10)
            if recent_trades:
                print("\n" + "=" * 80)
                print("📜 RECENT CLOSED TRADES")
                print("=" * 80)
                for trade in recent_trades[-10:]:
                    emoji = "✅" if trade['pnl_usd'] > 0 else "❌"
                    print(
                        f"{emoji} {trade['symbol']}: "
                        f"{trade['pnl_pct']:+.1f}% (${trade['pnl_usd']:+.2f}) | "
                        f"Reason: {trade['reason']}"
                    )
            
            print("\n✅ Scanner stopped\n")


async def main():
    """Main entry point"""
    # Load environment variables
    load_dotenv()
    
    # REPLACE ME: Configure your settings here
    BANKROLL = 50.0  # Starting capital in USD
    MODE = "simulate"  # "simulate" or "live"
    
    # Create runner
    runner = SimpleRunner(bankroll=BANKROLL, mode=MODE)
    
    try:
        # Initialize
        await runner.initialize()
        
        # Run!
        await runner.run()
    
    finally:
        # Always cleanup
        await runner.close()


if __name__ == "__main__":
    # Run the scanner
    asyncio.run(main())

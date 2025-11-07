# run_live.py
"""
LIVE SYSTEM - Scanner + Trader Combined

This script runs both:
1. Scanner - Finds new tokens from blockchain
2. Live Trader - Simulates trades and learns from outcomes

Press Ctrl+C to stop both.
"""
import asyncio
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from scanner.runner import ScannerRunner
from scanner.config import ScannerConfig
from live_trader.engine import LiveTradingEngine


async def run_combined_system():
    """Run scanner and live trader together"""
    
    print("=" * 100)
    print("🚀 BETA 3.1 LIVE SYSTEM - SCANNER + TRADER".center(100))
    print("=" * 100)
    print()
    
    # Validate scanner config
    config = ScannerConfig()
    errors = config.validate()
    
    if errors:
        print("⚠️  Configuration Issues:")
        for error in errors:
            print(f"  {error}")
        print()
    
    # Get bankroll from .env
    import os
    from dotenv import load_dotenv
    load_dotenv()
    bankroll = float(os.getenv('DEFAULT_BANKROLL', '50'))
    
    # Initialize both systems
    scanner = ScannerRunner()
    trader = LiveTradingEngine(initial_bankroll=bankroll)
    
    print("✅ Scanner initialized")
    print(f"✅ Trader initialized with ${bankroll:,.2f}")
    print()
    print("📊 System will:")
    print("   1. Scan blockchain for new tokens")
    print("   2. Save tokens to database")
    print("   3. Automatically simulate trades on them")
    print("   4. Track PnL and learn from outcomes")
    print()
    print("⏸️  Press Ctrl+C to stop")
    print("=" * 100)
    print()
    
    # Run both concurrently
    try:
        await asyncio.gather(
            scanner.run(),  # Scanner loop
            trader.run_trading_loop()  # Trader loop
        )
    except KeyboardInterrupt:
        print("\n\n⏸️  Stopping system...")
        await scanner.cleanup()
        await trader.close()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    try:
        asyncio.run(run_combined_system())
    except KeyboardInterrupt:
        print("\n\n✅ System stopped")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

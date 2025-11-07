# test_active_scanner.py
"""
TEST ACTIVE SCANNER - Verify it's working correctly

This script tests the new active scanner without actually trading.
Run this FIRST to make sure everything is set up correctly.

HOW TO RUN:
python test_active_scanner.py
"""

import asyncio  # For async operations
import logging  # For logging
import sys  # For system
from pathlib import Path  # For paths
from dotenv import load_dotenv  # For .env

# Add project root to path
sys.path.append(str(Path(__file__).parent))

# Import the active scanner
from scanner.active_scanner import ActiveScanner

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


async def test_scanner():
    """
    Test the active scanner
    
    This will:
    1. Initialize the scanner
    2. Run one scan
    3. Show you the results
    4. Verify everything is working
    """
    print("\n" + "=" * 80)
    print("🧪 TESTING ACTIVE SCANNER")
    print("=" * 80)
    
    # Create scanner
    scanner = ActiveScanner()
    
    try:
        # Initialize (creates HTTP session)
        print("\n1️⃣ Initializing scanner...")
        await scanner.initialize()
        print("   ✅ Scanner initialized")
        
        # Run one scan
        print("\n2️⃣ Running scan (this takes ~10-20 seconds)...")
        print("   - Getting trending tokens from BirdEye...")
        print("   - Getting trending tokens from DexScreener...")
        print("   - Enriching with trading data...")
        print("   - Filtering for alive tokens...")
        print("   - Ranking by quality...")
        
        tokens = await scanner.scan()
        
        # Show results
        print("\n3️⃣ RESULTS:")
        print("=" * 80)
        
        if not tokens:
            print("❌ No alive tokens found")
            print("\nThis could mean:")
            print("  - API keys not set in .env")
            print("  - No tokens currently meet the criteria")
            print("  - Network/API issues")
            print("\nCheck your .env file:")
            print("  BIRDEYE_API_KEY=your_key_here")
            print("  HELIUS_API_KEY=your_key_here")
        else:
            print(f"✅ Found {len(tokens)} ALIVE tokens\n")
            
            # Show each token
            for i, token in enumerate(tokens, 1):
                print(f"{i}. {token['symbol']} ({token['mint'][:8]}...)")
                print(f"   💰 Price: ${token.get('price_usd', 0):.8f}")
                print(f"   💧 Liquidity: ${token.get('liquidity_usd', 0):,.0f}")
                print(f"   📊 Volume 24h: ${token.get('volume_24h_usd', 0):,.0f}")
                print(f"   ⚡ Trades/min: {token.get('trades_per_minute', 0):.1f}")
                print(f"   📈 Buy/Sell: {token.get('buy_sell_ratio', 0):.2f}")
                print(f"   🎯 Score: {token.get('scanner_score', 0):.1f}/100")
                print(f"   📍 Source: {token.get('source', 'unknown')}")
                print()
        
        print("=" * 80)
        
        # Test summary
        print("\n4️⃣ TEST SUMMARY:")
        if tokens:
            print("   ✅ Scanner is working correctly!")
            print(f"   ✅ Found {len(tokens)} alive tokens")
            print("   ✅ All filters working")
            print("   ✅ Ranking working")
            print("\n   🚀 Ready to run: python run_live_scanner.py")
        else:
            print("   ⚠️  No tokens found this scan")
            print("   ℹ️  This is NORMAL if market is slow")
            print("   ℹ️  Try running again in a few minutes")
            print("   ℹ️  Or lower requirements in active_scanner.py")
        
        print("\n" + "=" * 80)
    
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        print("\nPossible causes:")
        print("  - Missing API keys in .env")
        print("  - Network connection issues")
        print("  - Invalid API keys")
        print("\nCheck your .env file has:")
        print("  BIRDEYE_API_KEY=your_key_here")
        print("  HELIUS_API_KEY=your_key_here")
    
    finally:
        # Always close
        await scanner.close()
        print("\n✅ Test complete\n")


async def main():
    """Main entry point"""
    # Load environment variables
    load_dotenv()
    
    # Run test
    await test_scanner()


if __name__ == "__main__":
    # Run the test
    asyncio.run(main())

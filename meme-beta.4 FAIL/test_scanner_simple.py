# test_scanner_simple.py
"""
SIMPLE SCANNER TEST - Run this first to check if scanner works!

This tests if the scanner can find tokens from BirdEye API.

USAGE:
    python test_scanner_simple.py
"""

import asyncio
import sys
from pathlib import Path

# Add project to path - this line makes imports work
sys.path.append(str(Path(__file__).parent))

# Now import scanner
from scanner.birdeye_scanner import BirdEyeScanner


async def test_scanner():
    """Test the scanner"""
    print("=" * 80)
    print("🧪 TESTING SCANNER")
    print("=" * 80)
    print()
    
    # Create scanner - this creates the scanner object
    scanner = BirdEyeScanner()
    print("✅ Scanner created")
    
    try:
        # Initialize scanner - this sets up HTTP connection
        print("🔌 Initializing scanner...")
        await scanner.initialize()
        print("✅ Scanner initialized")
        print()
        
        # Run one scan - this gets tokens from BirdEye API
        print("🔍 Running scan...")
        tokens = await scanner.scan()
        print()
        
        # Print results
        print("=" * 80)
        print(f"📊 RESULTS: Found {len(tokens)} quality tokens")
        print("=" * 80)
        print()
        
        if len(tokens) == 0:
            print("⚠️  WARNING: No tokens found!")
            print()
            print("This could mean:")
            print("1. BirdEye API is blocking you (check your API key)")
            print("2. No tokens meet quality filters right now")
            print("3. Network connectivity issue")
            print()
            print("Try checking your .env file for BIRDEYE_API_KEY")
        else:
            # Show first 5 tokens
            print("📋 Top 5 tokens found:")
            print()
            for i, token in enumerate(tokens[:5], 1):
                symbol = token.get('symbol', 'UNKNOWN')
                mint = token['mint']
                liquidity = token.get('liquidity_usd', 0)
                volume = token.get('volume_24h_usd', 0)
                buy_sell = token.get('buy_sell_ratio', 0)
                score = token.get('scanner_score', 0)
                
                print(f"{i}. {symbol}")
                print(f"   Mint: {mint[:16]}...")
                print(f"   Liquidity: ${liquidity:,.0f}")
                print(f"   Volume 24h: ${volume:,.0f}")
                print(f"   Buy/Sell Ratio: {buy_sell:.2f}")
                print(f"   Scanner Score: {score:.1f}/100")
                print()
            
            print("✅ Scanner is working correctly!")
    
    except Exception as e:
        print(f"❌ ERROR: {e}")
        print()
        import traceback
        print("Full error details:")
        print(traceback.format_exc())
    
    finally:
        # Clean up - this closes the HTTP connection
        print("🔌 Closing scanner...")
        await scanner.close()
        print("✅ Scanner closed")
        print()
        print("=" * 80)


if __name__ == "__main__":
    # Run the test
    asyncio.run(test_scanner())

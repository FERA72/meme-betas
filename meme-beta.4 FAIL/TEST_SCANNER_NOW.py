# TEST_SCANNER_NOW.py
"""
Quick test to verify the scanner works
Run: python TEST_SCANNER_NOW.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from scanner.birdeye_scanner import BirdEyeScanner


async def test():
    print("=" * 80)
    print("🧪 TESTING FIXED SCANNER")
    print("=" * 80)
    print()
    
    scanner = BirdEyeScanner()
    
    try:
        print("Step 1: Initializing scanner...")
        await scanner.initialize()
        print("✅ Scanner initialized\n")
        
        print("Step 2: Running scan...")
        tokens = await scanner.scan()
        print()
        
        print("=" * 80)
        print(f"📊 RESULTS: Found {len(tokens)} tokens")
        print("=" * 80)
        print()
        
        if len(tokens) > 0:
            print("✅ SUCCESS! Scanner is working!")
            print()
            print("Top tokens found:")
            for i, token in enumerate(tokens[:5], 1):
                print(f"  {i}. {token['symbol']}")
                print(f"     Liquidity: ${token['liquidity_usd']:,.0f}")
                print(f"     Volume 24h: ${token['volume_24h_usd']:,.0f}")
                print(f"     Score: {token['scanner_score']:.1f}/100")
                print()
            
            print("=" * 80)
            print("🎉 YOUR SCANNER IS NOW WORKING!")
            print("=" * 80)
            print()
            print("Next step: Run your system:")
            print("  python complete_runner.py --mode simulate --hours 0.5")
            print()
        else:
            print("⚠️  Scanner ran but found 0 tokens")
            print()
            print("Possible reasons:")
            print("1. BirdEye API key issue - check your .env file")
            print("2. No trending tokens right now (try again in a few minutes)")
            print("3. All tokens filtered out (filters might still be too strict)")
            print()
    
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await scanner.close()
        print("Scanner closed.")


if __name__ == "__main__":
    asyncio.run(test())

# test_scanner_output.py
"""
TEST: Is the scanner finding tokens?
"""

import asyncio
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from scanner.integrated_scanner import IntegratedScanner
from dotenv import load_dotenv

async def main():
    load_dotenv()
    
    print("=" * 80)
    print("🔍 TESTING SCANNER OUTPUT")
    print("=" * 80)
    print()
    
    # Create scanner
    scanner = IntegratedScanner()
    await scanner.initialize()
    
    print("✅ Scanner initialized")
    print()
    print("Scanning for tokens... (this may take 10-30 seconds)")
    print()
    
    # Run 3 scan cycles
    for i in range(3):
        print(f"📡 Scan cycle {i+1}/3...")
        tokens = await scanner.scan()
        
        if tokens:
            print(f"✅ Found {len(tokens)} tokens:")
            print()
            for token in tokens:
                symbol = token.get('symbol', 'UNKNOWN')
                mint = token.get('mint', 'N/A')
                source = token.get('source', 'unknown')
                liq = token.get('liquidity_usd', 0)
                vol = token.get('volume_24h_usd', 0)
                progress = token.get('bonding_curve_progress', 0)
                
                print(f"  • {symbol} ({mint[:8]}...)")
                print(f"    Source: {source}")
                print(f"    Liquidity: ${liq:,.0f}")
                print(f"    Volume 24h: ${vol:,.0f}")
                if progress:
                    print(f"    Bonding progress: {progress:.1f}%")
                print()
        else:
            print("❌ No tokens found in this cycle")
            print()
        
        # Wait before next cycle
        if i < 2:
            await asyncio.sleep(10)
    
    await scanner.close()
    
    print()
    print("=" * 80)
    print("✅ SCANNER TEST COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())

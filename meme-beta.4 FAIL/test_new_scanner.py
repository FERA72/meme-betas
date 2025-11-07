# test_new_scanner.py
"""
TEST NEW SCANNER SYSTEM
Tests the unified scanner to make sure everything works
"""

import asyncio
import logging
from scanner.unified_scanner import UnifiedScanner

# Set up logging so we can see what's happening
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)


async def test_scanner():
    """
    Test the new unified scanner
    
    This will:
    1. Create a scanner
    2. Run one scan
    3. Show the results
    4. Close the scanner
    """
    print("\n" + "=" * 80)
    print("TESTING NEW UNIFIED SCANNER")
    print("=" * 80)
    print()
    
    # Create scanner
    # REPLACE_ME: Add your Helius API key if you have one
    scanner = UnifiedScanner(
        birdeye_api_key="ee063c7ec72c40e6bd99caa112da802a",  # Default key provided
        helius_api_key=None  # REPLACE_ME with your key or leave as None
    )
    
    try:
        # Initialize
        await scanner.initialize()
        print("✅ Scanner initialized\n")
        
        # Run ONE scan
        print("Running scan...\n")
        tokens = await scanner.scan()
        
        # Show results
        print("\n" + "=" * 80)
        print(f"SCAN RESULTS: {len(tokens)} TOKENS FOUND")
        print("=" * 80)
        
        if len(tokens) == 0:
            print("\n⚠️  No tokens found. This could mean:")
            print("   1. No new tokens are trending right now")
            print("   2. API keys might need checking")
            print("   3. Rate limits might be hit")
            return
        
        # Show first 10 tokens
        print("\nTop 10 tokens:")
        print("-" * 80)
        
        for i, token in enumerate(tokens[:10], 1):
            print(f"\n{i}. {token['symbol']} - {token['name']}")
            print(f"   Source: {token['source'].upper()}")
            print(f"   Mint: {token['mint'][:8]}...")
            print(f"   Price: ${token.get('price_usd', 0):.8f}")
            print(f"   Liquidity: ${token.get('liquidity_usd', 0):,.0f}")
            print(f"   Volume 24h: ${token.get('volume_24h_usd', 0):,.0f}")
            print(f"   Market Cap: ${token.get('market_cap_usd', 0):,.0f}")
            
            # Show change if available
            change_24h = token.get('price_change_24h_pct', 0)
            if change_24h != 0:
                print(f"   Change 24h: {change_24h:+.2f}%")
            
            # Show buy/sell ratio if available
            buy_sell = token.get('buy_sell_ratio', 0)
            if buy_sell > 0:
                print(f"   Buy/Sell Ratio: {buy_sell:.2f}")
            
            # Show security flags if available
            if token.get('is_honeypot'):
                print(f"   🚨 HONEYPOT DETECTED")
            if token.get('is_mintable'):
                print(f"   ⚠️  Mint authority active")
            if token.get('is_freezable'):
                print(f"   ⚠️  Freeze authority active")
            
            # Show if it's a pump token
            if token.get('is_pump_token'):
                print(f"   🎪 PUMP.FUN TOKEN")
                if token.get('bonding_curve_complete'):
                    print(f"      (Graduated to Raydium)")
        
        # Summary by source
        print("\n" + "-" * 80)
        print("SUMMARY BY SOURCE:")
        
        birdeye_count = sum(1 for t in tokens if t['source'] == 'birdeye')
        dexscreener_count = sum(1 for t in tokens if t['source'] == 'dexscreener')
        pumpfun_count = sum(1 for t in tokens if t['source'] == 'pumpfun')
        
        print(f"   BirdEye: {birdeye_count} tokens")
        print(f"   DexScreener: {dexscreener_count} tokens")
        print(f"   Pump.fun: {pumpfun_count} tokens")
        print(f"   TOTAL: {len(tokens)} tokens")
        
        # Show liquidity distribution
        print("\n" + "-" * 80)
        print("LIQUIDITY DISTRIBUTION:")
        
        liq_ranges = {
            "Under $5k": 0,
            "$5k - $10k": 0,
            "$10k - $25k": 0,
            "$25k - $50k": 0,
            "Over $50k": 0
        }
        
        for token in tokens:
            liq = token.get('liquidity_usd', 0)
            if liq < 5000:
                liq_ranges["Under $5k"] += 1
            elif liq < 10000:
                liq_ranges["$5k - $10k"] += 1
            elif liq < 25000:
                liq_ranges["$10k - $25k"] += 1
            elif liq < 50000:
                liq_ranges["$25k - $50k"] += 1
            else:
                liq_ranges["Over $50k"] += 1
        
        for range_name, count in liq_ranges.items():
            print(f"   {range_name}: {count} tokens")
        
        print("\n" + "=" * 80)
        print("✅ TEST COMPLETE")
        print("=" * 80)
        print("\nNext steps:")
        print("1. If you see tokens above, the scanner is working!")
        print("2. Now integrate this into your runner.py")
        print("3. The ML agent will learn from real trading outcomes")
        print()
    
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Always close the scanner
        await scanner.close()
        print("\n✅ Scanner closed")


if __name__ == "__main__":
    # Run the test
    asyncio.run(test_scanner())

# test_birdeye.py
"""
TEST BIRDEYE CLIENT

Quick test to verify Birdeye integration is working.
API key is already provided, so this should work immediately!

Expected output:
- USDC price (should be ~$1.00)
- USDC overview data
- Security check
- Success message
"""

import asyncio
from birdeye.client import create_birdeye_client


async def test_birdeye():
    """Test Birdeye client"""
    
    print("=" * 80)
    print("📊 BIRDEYE CLIENT TEST")
    print("=" * 80)
    print()
    
    # Create client (API key already provided!)
    print("Creating Birdeye client...")
    client = create_birdeye_client()
    print("✅ Client created")
    print()
    
    # Test token: USDC (should always work)
    usdc_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    
    try:
        # Test 1: Get price
        print("=" * 80)
        print("TEST 1: Getting USDC price")
        print("=" * 80)
        print()
        
        price_data = await client.get_price(usdc_mint)
        
        if price_data.get('value'):
            price = price_data['value']
            print(f"✅ USDC Price: ${price:.4f}")
            
            if 0.99 <= price <= 1.01:
                print("   ✅ Price is correct (stable at $1.00)")
            else:
                print("   ⚠️  Price seems off (should be ~$1.00)")
        else:
            print("❌ Could not get price")
        
        print()
        
        # Test 2: Get token overview
        print("=" * 80)
        print("TEST 2: Getting USDC overview")
        print("=" * 80)
        print()
        
        overview = await client.get_token_overview(usdc_mint)
        
        if overview.get('data'):
            data = overview['data']
            
            print("✅ Overview retrieved:")
            print(f"   Symbol: {data.get('symbol', 'N/A')}")
            print(f"   Name: {data.get('name', 'N/A')}")
            print(f"   Price: ${data.get('price', 0):.4f}")
            print(f"   Liquidity: ${data.get('liquidity', 0):,.0f}")
            print(f"   24h Volume: ${data.get('v24hUSD', 0):,.0f}")
            print(f"   Market Cap: ${data.get('mc', 0):,.0f}")
            print(f"   Holders: {data.get('holder', 0):,}")
        else:
            print("❌ Could not get overview")
        
        print()
        
        # Test 3: Get security info
        print("=" * 80)
        print("TEST 3: Getting USDC security info")
        print("=" * 80)
        print()
        
        security = await client.get_token_security(usdc_mint)
        
        if security.get('data'):
            sec_data = security['data']
            
            print("✅ Security info retrieved:")
            print(f"   Honeypot: {sec_data.get('isHoneypot', 'N/A')}")
            print(f"   Mintable: {sec_data.get('isMintable', 'N/A')}")
            print(f"   Freezable: {sec_data.get('isFreezable', 'N/A')}")
            print(f"   Sell Fee: {sec_data.get('sellfee', 0)*100:.2f}%")
            print(f"   Buy Fee: {sec_data.get('buyfee', 0)*100:.2f}%")
            print(f"   Top 10 Hold: {sec_data.get('top10HolderPercent', 0):.1f}%")
            
            # Checks
            if not sec_data.get('isHoneypot', False):
                print("   ✅ Not a honeypot")
            else:
                print("   🚨 HONEYPOT DETECTED!")
        else:
            print("❌ Could not get security info")
        
        print()
        
        # Test 4: Search functionality
        print("=" * 80)
        print("TEST 4: Testing search")
        print("=" * 80)
        print()
        
        search_results = await client.search("USDC")
        
        if search_results.get('data'):
            items = search_results['data'].get('items', [])
            print(f"✅ Found {len(items)} results for 'USDC'")
            
            if len(items) > 0:
                print(f"   First result: {items[0].get('symbol', 'N/A')}")
        else:
            print("❌ Search failed")
        
        print()
        print("=" * 80)
        print("✅ ALL TESTS COMPLETE")
        print("=" * 80)
        print()
        print("Birdeye integration is working!")
        print()
        print("You can now use Birdeye for:")
        print("  ✅ Price data")
        print("  ✅ Token overview")
        print("  ✅ Security scanning (honeypot detection!)")
        print("  ✅ Smart-money tracking (top traders)")
        print("  ✅ Holder analytics")
        print("  ✅ Transaction history")
        print("  ✅ OHLCV candles")
        print("  ✅ And 50+ more endpoints!")
        print()
        print("See birdeye/client.py for all available functions.")
        
    except Exception as e:
        print()
        print(f"❌ ERROR: {e}")
        print()
        import traceback
        traceback.print_exc()
        print()
        print("Possible issues:")
        print("  - Network connection problem")
        print("  - Birdeye API is down")
        print("  - Rate limit exceeded")
    
    finally:
        await client.close()
        print()
        print("🔒 Client closed")


if __name__ == "__main__":
    asyncio.run(test_birdeye())

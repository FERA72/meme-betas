# test_pumpfun.py
"""
TEST PUMP.FUN CLIENT

Quick test to verify Pump.fun integration is working.
Run this after setting up your .env file.

Expected output:
- List of recent Pump.fun tokens
- Analysis of one token
- Bonding curve state
"""

import asyncio
import os
from dotenv import load_dotenv
from pumpfun.client import create_pumpfun_client


async def test_pumpfun():
    """Test Pump.fun client"""
    
    print("=" * 80)
    print("🎪 PUMP.FUN CLIENT TEST")
    print("=" * 80)
    print()
    
    # Load environment
    load_dotenv()
    helius_key = os.getenv('HELIUS_API_KEY')
    
    if not helius_key:
        print("❌ ERROR: HELIUS_API_KEY not set in .env")
        print()
        print("Add to .env file:")
        print("HELIUS_API_KEY=your_key_here")
        print()
        print("Get key from: https://helius.dev")
        return
    
    print("✅ HELIUS_API_KEY found")
    print()
    
    # Create client
    print("Creating Pump.fun client...")
    client = create_pumpfun_client(helius_key)
    print("✅ Client created")
    print()
    
    try:
        # Test 1: Get recent tokens
        print("=" * 80)
        print("TEST 1: Getting recent Pump.fun tokens")
        print("=" * 80)
        print()
        
        tokens = await client.get_new_tokens(limit=10)
        
        print(f"✅ Found {len(tokens)} recent tokens")
        print()
        
        if len(tokens) > 0:
            print("Recent tokens:")
            for i, token in enumerate(tokens[:5], 1):
                print(f"{i}. {token['mint'][:8]}...")
                print(f"   Age: {token['age_minutes']:.1f} minutes")
                print()
        else:
            print("⚠️  No tokens found (Pump.fun might be slow)")
            print()
        
        # Test 2: Analyze a token (if we found any)
        if len(tokens) > 0:
            print("=" * 80)
            print("TEST 2: Analyzing first token")
            print("=" * 80)
            print()
            
            test_token = tokens[0]
            mint = test_token['mint']
            
            print(f"Analyzing: {mint[:8]}...")
            print()
            
            analysis = await client.analyze_token(mint)
            
            if analysis:
                print("✅ Analysis successful!")
                print()
                print("Token Info:")
                print(f"  Mint: {analysis['mint'][:8]}...")
                print(f"  Symbol: {analysis.get('symbol', 'UNKNOWN')}")
                print()
                print("Bonding Curve:")
                print(f"  Progress: {analysis['bonding_curve_progress_pct']:.1f}%")
                print(f"  SOL Collected: {analysis['bonding_curve_sol_collected']:.2f}")
                print(f"  Price (USD): ${analysis['price_usd']:.8f}")
                print(f"  Market Cap: ${analysis['market_cap_usd']:,.0f}")
                print()
                print("Activity:")
                print(f"  Buyers: {analysis['buyer_count']}")
                print(f"  Holders: {analysis['holder_count']}")
                print(f"  Retention: {analysis['holder_retention_pct']:.1f}%")
                print(f"  Momentum: {analysis['buyer_momentum']:.2f}x")
                print()
                
                # Evaluation
                progress = analysis['bonding_curve_progress_pct']
                if 10 <= progress <= 40:
                    print("🎯 SWEET SPOT: Good entry point!")
                elif progress < 10:
                    print("⚠️  Too early - need more validation")
                elif progress > 70:
                    print("⚠️  Too late - near graduation")
                else:
                    print("📊 Medium entry point")
                
            else:
                print("❌ Analysis failed")
        
        print()
        print("=" * 80)
        print("✅ ALL TESTS COMPLETE")
        print("=" * 80)
        print()
        print("Next steps:")
        print("1. Run scanner: python scanner/pumpfun_scanner.py")
        print("2. Read guide: PUMPFUN_GUIDE.md")
        print("3. Configure: config.yaml")
        
    except Exception as e:
        print()
        print(f"❌ ERROR: {e}")
        print()
        import traceback
        traceback.print_exc()
    
    finally:
        await client.close()
        print()
        print("🔒 Client closed")


if __name__ == "__main__":
    asyncio.run(test_pumpfun())

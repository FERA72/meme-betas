# test_everything.py
"""
QUICK TEST SCRIPT

Tests all components to make sure beta.4 is working:
1. Price fetcher
2. Database (optional)
3. Scanner
4. Trading engine

USAGE:
    python test_everything.py
"""

import asyncio  # For async operations
import sys  # System functions
from pathlib import Path  # File paths
import os  # Environment variables
from dotenv import load_dotenv  # Load .env


async def test_price_fetcher():
    """Test if price fetching works"""
    print("\n" + "=" * 80)
    print("🧪 TEST 1: Price Fetcher")
    print("=" * 80)
    print()
    
    try:
        from live_engine.price_fetcher import PriceFetcher
        
        fetcher = PriceFetcher()
        
        # Test with USDC (always exists)
        usdc_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        
        print(f"Fetching USDC price...")
        price = await fetcher.get_price(usdc_mint)
        
        if price:
            print(f"✅ Price fetcher works! USDC = ${price:.6f}")
            
            # Should be close to $1.00
            if 0.99 <= price <= 1.01:
                print(f"   ✅ Price is correct (close to $1.00)")
            else:
                print(f"   ⚠️  Price seems wrong (expected ~$1.00)")
        else:
            print("❌ Could not fetch price")
            return False
        
        await fetcher.close()
        print()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_database():
    """Test database connection (optional)"""
    print("\n" + "=" * 80)
    print("🧪 TEST 2: Database (Optional)")
    print("=" * 80)
    print()
    
    try:
        from db.integration import DatabaseIntegration
        
        db = DatabaseIntegration()
        await db.connect()
        
        print("✅ Database connected")
        await db.close()
        print("✅ Database closed")
        print()
        return True
        
    except Exception as e:
        print(f"⚠️  Database not available: {e}")
        print("   This is OK! Bot will work without database")
        print()
        return True  # Not required


async def test_scanner():
    """Test scanner"""
    print("\n" + "=" * 80)
    print("🧪 TEST 3: Scanner")
    print("=" * 80)
    print()
    
    # Check for HELIUS_API_KEY
    helius_key = os.getenv('HELIUS_API_KEY')
    
    if not helius_key or helius_key == 'your_key_here':
        print("❌ HELIUS_API_KEY not set!")
        print("   Edit .env file and add your key")
        print("   Get one from: https://helius.dev")
        return False
    
    print(f"✅ HELIUS_API_KEY found: {helius_key[:10]}...")
    
    try:
        from scanner.integrated_scanner import IntegratedScanner
        
        scanner = IntegratedScanner()
        await scanner.initialize()
        
        print("✅ Scanner initialized")
        
        # Try to scan (might not find tokens immediately)
        print("   Testing scan (this might take a few seconds)...")
        tokens = await scanner.scan()
        
        print(f"✅ Scan completed ({len(tokens)} tokens found)")
        
        await scanner.close()
        print()
        return True
        
    except Exception as e:
        print(f"❌ Scanner error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_trading_engine():
    """Test trading engine"""
    print("\n" + "=" * 80)
    print("🧪 TEST 4: Trading Engine")
    print("=" * 80)
    print()
    
    try:
        from live_engine.trading_engine import TradingEngine
        
        # Test simulate mode
        engine = TradingEngine(
            bankroll=10.0,
            mode="simulate",
            database=None
        )
        
        await engine.initialize()
        
        print("✅ Trading engine initialized (simulate mode)")
        
        # Test adding a token
        test_token = {
            'mint': 'test123',
            'symbol': 'TEST',
            'price_usd': 0.00001,
            'bonding_curve_progress': 30,
            'age_minutes': 5,
            'liquidity_usd': 10000
        }
        
        await engine.add_token(test_token)
        
        print("✅ Can add tokens to engine")
        
        # Test stats
        stats = engine.get_stats()
        print(f"✅ Can get stats: ${stats['bankroll']:.2f} bankroll")
        
        print()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all tests"""
    load_dotenv()
    
    print("\n" + "=" * 80)
    print("🚀 TESTING BETA.4 COMPONENTS")
    print("=" * 80)
    
    results = {
        'price_fetcher': False,
        'database': False,
        'scanner': False,
        'trading_engine': False
    }
    
    # Run tests
    results['price_fetcher'] = await test_price_fetcher()
    results['database'] = await test_database()
    results['scanner'] = await test_scanner()
    results['trading_engine'] = await test_trading_engine()
    
    # Summary
    print("=" * 80)
    print("📊 TEST SUMMARY")
    print("=" * 80)
    print()
    
    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"   {name}: {status}")
    
    print()
    
    # Check if critical components passed
    critical = ['price_fetcher', 'scanner', 'trading_engine']
    critical_passed = all(results[c] for c in critical)
    
    if critical_passed:
        print("=" * 80)
        print("✅ ALL CRITICAL TESTS PASSED!")
        print("=" * 80)
        print()
        print("🚀 You're ready to run beta.4!")
        print()
        print("Next steps:")
        print("   1. Run simulation: python complete_runner.py --mode simulate --hours 4")
        print("   2. Train model: python training/train_from_db.py")
        print("   3. Run live: python complete_runner.py --mode live")
        print()
    else:
        print("=" * 80)
        print("❌ SOME TESTS FAILED")
        print("=" * 80)
        print()
        print("Please fix the errors above before running beta.4")
        print()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTest interrupted")
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()

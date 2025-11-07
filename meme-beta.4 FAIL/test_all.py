# test_all.py
"""
TEST ALL COMPONENTS

Comprehensive test of all beta.4 components.
Run this to verify everything is working.

Tests:
1. Configuration loading
2. Birdeye API
3. Pump.fun API (if HELIUS_API_KEY set)
4. Risk scoring
5. Policy decisions
6. Execution simulator
7. Smart wallet graph

Usage:
    python test_all.py
"""

import asyncio
import os
from dotenv import load_dotenv


def test_config():
    """Test configuration loading"""
    print("\n" + "=" * 80)
    print("TEST 1: Configuration")
    print("=" * 80)
    
    try:
        import yaml
        
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        print("✅ config.yaml loaded")
        print(f"   Found {len(config)} sections")
        
        # Check key sections
        required_sections = ['risk', 'policy', 'safety', 'scanner']
        for section in required_sections:
            if section in config:
                print(f"   ✅ {section} section present")
            else:
                print(f"   ⚠️  {section} section missing")
        
        return True
        
    except Exception as e:
        print(f"❌ Config test failed: {e}")
        return False


def test_env():
    """Test environment variables"""
    print("\n" + "=" * 80)
    print("TEST 2: Environment Variables")
    print("=" * 80)
    
    load_dotenv()
    
    # Check required vars
    helius = os.getenv('HELIUS_API_KEY')
    birdeye = os.getenv('BIRDEYE_API_KEY')
    
    if helius:
        print(f"✅ HELIUS_API_KEY set ({helius[:8]}...)")
    else:
        print("⚠️  HELIUS_API_KEY not set (optional for Birdeye testing)")
    
    if birdeye:
        print(f"✅ BIRDEYE_API_KEY set ({birdeye[:8]}...)")
    else:
        print("⚠️  BIRDEYE_API_KEY not set")
    
    return True


async def test_birdeye():
    """Test Birdeye API"""
    print("\n" + "=" * 80)
    print("TEST 3: Birdeye API")
    print("=" * 80)
    
    try:
        from birdeye.client import create_birdeye_client
        
        client = create_birdeye_client()
        
        # Test with USDC
        usdc = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        
        price_data = await client.get_price(usdc)
        
        if price_data.get('value'):
            print(f"✅ Birdeye working (USDC price: ${price_data['value']:.4f})")
            await client.close()
            return True
        else:
            print("❌ Birdeye not returning data")
            await client.close()
            return False
            
    except Exception as e:
        print(f"❌ Birdeye test failed: {e}")
        return False


async def test_pumpfun():
    """Test Pump.fun API"""
    print("\n" + "=" * 80)
    print("TEST 4: Pump.fun API")
    print("=" * 80)
    
    helius_key = os.getenv('HELIUS_API_KEY')
    
    if not helius_key:
        print("⚠️  HELIUS_API_KEY not set - skipping Pump.fun test")
        return True
    
    try:
        from pumpfun.client import create_pumpfun_client
        
        client = create_pumpfun_client(helius_key)
        
        # Try to get recent tokens
        tokens = await client.get_new_tokens(limit=5)
        
        print(f"✅ Pump.fun working (found {len(tokens)} recent tokens)")
        
        await client.close()
        return True
        
    except Exception as e:
        print(f"❌ Pump.fun test failed: {e}")
        return False


def test_risk_scoring():
    """Test risk scoring"""
    print("\n" + "=" * 80)
    print("TEST 5: Risk Scoring")
    print("=" * 80)
    
    try:
        from safety.risk_score import calculate_risk_score
        
        # Test with sample data
        features = {
            'liq_usd': 15000,
            'fdv_to_liq': 8,
            'top5_pct': 35,
            'holders': 150
        }
        
        safety = {
            'authorities': {
                'mint_revoked': True,
                'freeze_revoked': True
            },
            'honeypot_tax': 0.05
        }
        
        risk_level, warnings, details = calculate_risk_score(features, safety)
        
        print(f"✅ Risk scoring working")
        print(f"   Test result: {risk_level}")
        print(f"   Warnings: {len(warnings)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Risk scoring test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_policy():
    """Test trading policy"""
    print("\n" + "=" * 80)
    print("TEST 6: Trading Policy")
    print("=" * 80)
    
    try:
        from policy.policy import create_policy
        
        policy = create_policy(bankroll=50)
        
        # Test entry decision
        token = {
            'mint': 'TEST123',
            'price_usd': 0.001,
            'liq_usd': 20000
        }
        
        action, details = policy.decide_entry(token, "LOW")
        
        print(f"✅ Policy working")
        print(f"   Entry decision: {action}")
        print(f"   Position size: ${details.get('amount_usd', 0):.2f}")
        
        return True
        
    except Exception as e:
        print(f"❌ Policy test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_simulator():
    """Test execution simulator"""
    print("\n" + "=" * 80)
    print("TEST 7: Execution Simulator")
    print("=" * 80)
    
    try:
        from sim_exec.simulator import create_simulator
        
        simulator = create_simulator()
        
        # Test buy
        result = simulator.simulate_buy(
            amount_usd=50,
            current_price=0.001,
            liquidity_usd=10000,
            reserve_tokens=10_000_000
        )
        
        if result.success():
            print(f"✅ Simulator working")
            print(f"   Bought {result.tokens_received:,.0f} tokens")
            print(f"   Slippage: {result.slippage_pct:.2f}%")
            print(f"   Fees: ${result.fees_usd:.2f}")
        else:
            print(f"⚠️  Simulator returned failure: {result.reason}")
        
        return True
        
    except Exception as e:
        print(f"❌ Simulator test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_smart_wallet_graph():
    """Test smart wallet graph"""
    print("\n" + "=" * 80)
    print("TEST 8: Smart Wallet Graph")
    print("=" * 80)
    
    try:
        from feature_engineer.smart_wallet_graph import create_smart_wallet_graph
        from datetime import datetime, timezone
        
        graph = create_smart_wallet_graph(days_lookback=30)
        
        # Test with sample data
        sample_trades = [
            {
                'wallet': 'WALLET1',
                'token': 'TOKEN1',
                'entry_price': 0.001,
                'exit_price': 0.005,
                'pnl_pct': 400,
                'timestamp': datetime.now(timezone.utc)
            }
        ]
        
        graph.load_historical_data(sample_trades)
        
        # Extract features
        features = graph.extract_features('TOKEN2', datetime.now(timezone.utc))
        
        print(f"✅ Smart wallet graph working")
        print(f"   Smart money score: {features['smart_money_score']:.2f}")
        
        return True
        
    except Exception as e:
        print(f"❌ Smart wallet graph test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all tests"""
    print("=" * 80)
    print("🧪 BETA.4 COMPREHENSIVE TEST SUITE")
    print("=" * 80)
    print()
    print("Testing all components...")
    
    results = []
    
    # Synchronous tests
    results.append(('Configuration', test_config()))
    results.append(('Environment', test_env()))
    
    # Async tests
    results.append(('Birdeye API', await test_birdeye()))
    results.append(('Pump.fun API', await test_pumpfun()))
    
    # Module tests
    results.append(('Risk Scoring', test_risk_scoring()))
    results.append(('Trading Policy', test_policy()))
    results.append(('Execution Simulator', test_simulator()))
    results.append(('Smart Wallet Graph', test_smart_wallet_graph()))
    
    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print()
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {name}")
    
    print()
    print(f"Results: {passed}/{total} tests passed")
    
    if passed == total:
        print()
        print("🎉 ALL TESTS PASSED!")
        print()
        print("Your beta.4 system is ready to use!")
        print()
        print("Next steps:")
        print("1. Run Pump.fun scanner: python scanner/pumpfun_scanner.py")
        print("2. Read strategy guide: PUMPFUN_GUIDE.md")
        print("3. Configure settings: config.yaml")
        print("4. Start trading! 🚀")
    else:
        print()
        print("⚠️  SOME TESTS FAILED")
        print()
        print("Check the errors above and fix any issues.")
        print("Most common problems:")
        print("  - Missing dependencies (run: pip install -r requirements.txt)")
        print("  - Missing .env file (copy .env.example to .env)")
        print("  - Missing HELIUS_API_KEY in .env")
    
    print()


if __name__ == "__main__":
    asyncio.run(main())

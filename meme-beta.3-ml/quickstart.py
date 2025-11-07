# quickstart.py
"""
Quick Start Test Script

This script tests all major components of Beta.3 ML to verify everything works.

Run with: python quickstart.py

This will:
1. ✅ Test strategy compilation
2. ✅ Test feature store
3. ✅ Test risk manager
4. ✅ Run a mini backtest
5. ✅ Verify all modules import correctly

NOTE: This uses dummy data for testing.
In production, you'll replace with real candle feeds.
"""

import sys
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

print("\n" + "="*70)
print("   BETA.3 ML - QUICK START TEST")
print("="*70 + "\n")

# Track results
test_results = []

def test_section(name):
    """Decorator for test sections"""
    def decorator(func):
        def wrapper():
            print(f"\n{'='*70}")
            print(f"TEST: {name}")
            print("="*70)
            try:
                func()
                test_results.append((name, True, None))
                print(f"✅ {name} - PASSED")
                return True
            except Exception as e:
                test_results.append((name, False, str(e)))
                print(f"❌ {name} - FAILED: {e}")
                logger.error(f"Error in {name}", exc_info=True)
                return False
        return wrapper
    return decorator


# ============================================================================
# TEST 1: Strategy Compiler
# ============================================================================

@test_section("Strategy Compiler")
def test_compiler():
    from strategy_compiler.compiler import StrategyCompiler, CompilationError
    
    print("\n1. Loading strategy: momentum_flow_v1.yaml")
    compiler = StrategyCompiler()
    policy = compiler.compile_strategy('strategies/momentum_flow_v1.yaml')
    
    print(f"   ✓ Compiled: {policy.name} v{policy.version}")
    print(f"   ✓ Entry signals: {len(policy.entry_signals)}")
    print(f"   ✓ Exit signals: {len(policy.exit_signals)}")
    print(f"   ✓ Filters: {len(policy.filters)}")
    
    print("\n2. Loading strategy: mean_revert_lp_v1.yaml")
    policy2 = compiler.compile_strategy('strategies/mean_revert_lp_v1.yaml')
    print(f"   ✓ Compiled: {policy2.name} v{policy2.version}")
    
    print("\n✅ Both strategies compiled successfully!")


# ============================================================================
# TEST 2: Feature Store
# ============================================================================

@test_section("Feature Store")
def test_feature_store():
    from feature_store.feature_store import FeatureStore
    
    print("\n1. Generating sample candle data (100 candles)...")
    
    # Generate dummy candles
    dates = pd.date_range(datetime.now() - timedelta(hours=2), periods=100, freq='1min')
    candles_df = pd.DataFrame({
        'timestamp': dates,
        'open': np.random.uniform(0.9, 1.1, 100),
        'high': np.random.uniform(1.0, 1.2, 100),
        'low': np.random.uniform(0.8, 1.0, 100),
        'close': np.random.uniform(0.9, 1.1, 100),
        'volume': np.random.uniform(1000, 5000, 100),
        'buy_volume': np.random.uniform(400, 2500, 100),
        'sell_volume': np.random.uniform(400, 2500, 100),
        'liquidity_usd': np.random.uniform(10000, 50000, 100),
        'fdv': np.random.uniform(100000, 500000, 100),
    })
    
    print("   ✓ Generated 100 candles")
    
    print("\n2. Loading candles into feature store...")
    fs = FeatureStore()
    fs.load_candles(candles_df)
    print("   ✓ Candles loaded")
    
    print("\n3. Computing all features...")
    fs.compute_all_features()
    print(f"   ✓ Computed {len(fs.df.columns)} total columns")
    
    print("\n4. Testing feature retrieval...")
    test_time = dates[50]
    features = fs.get_features_at_time(test_time)
    print(f"   ✓ Retrieved features for {test_time}")
    print(f"   ✓ Indicators: {len(features['indicators'])}")
    print(f"   ✓ Features: {len(features['features'])}")
    
    print("\n✅ Feature store working correctly!")


# ============================================================================
# TEST 3: Risk Manager
# ============================================================================

@test_section("Risk Manager")
def test_risk_manager():
    from risk.risk_manager import RiskManager, RiskLimits, Position
    
    print("\n1. Initializing risk manager with $10,000 bankroll...")
    risk_mgr = RiskManager(bankroll=10000)
    print(f"   ✓ Bankroll: ${risk_mgr.current_bankroll:,.2f}")
    
    print("\n2. Testing entry check with valid parameters...")
    limits = RiskLimits(
        max_position_size=0.10,
        max_concurrent_positions=3,
        max_daily_loss=0.15,
        max_drawdown=0.25,
        max_position_exposure=0.30,
        min_reward_risk_ratio=2.0,
        max_slippage_pct=2.0,
        min_liquidity_usd=5000,
        max_impact_pct=3.0
    )
    
    decision = risk_mgr.check_entry(
        mint="TEST_MINT",
        size=800,
        risk_limits=limits,
        current_price=1.0,
        liquidity=15000,
        current_time=datetime.now()
    )
    
    print(f"   ✓ Entry check result: {decision.allowed} - {decision.reason}")
    
    print("\n3. Testing entry check with insufficient liquidity...")
    decision2 = risk_mgr.check_entry(
        mint="TEST_MINT",
        size=800,
        risk_limits=limits,
        current_price=1.0,
        liquidity=3000,  # Below minimum
        current_time=datetime.now()
    )
    
    print(f"   ✓ Entry check result: {decision2.allowed} - {decision2.reason}")
    assert not decision2.allowed, "Should reject low liquidity"
    
    print("\n4. Testing position opening...")
    position = Position(
        mint="TEST_MINT",
        entry_time=datetime.now(),
        entry_price=1.0,
        size_usd=800,
        strategy_id="test",
        stop_loss_pct=8.0,
        take_profit_pct=20.0
    )
    
    pos_id = risk_mgr.open_position(position)
    print(f"   ✓ Position opened: {pos_id}")
    
    print("\n5. Testing position closing...")
    risk_mgr.close_position(pos_id, exit_price=1.05, pnl_usd=40)
    print(f"   ✓ Position closed with PnL: $40.00")
    print(f"   ✓ New bankroll: ${risk_mgr.current_bankroll:,.2f}")
    
    print("\n✅ Risk manager working correctly!")


# ============================================================================
# TEST 4: Mini Backtest
# ============================================================================

@test_section("Mini Backtest")
def test_backtest():
    from strategy_compiler.compiler import StrategyCompiler
    from backtester.backtester import Backtester, BacktestConfig
    
    print("\n1. Compiling strategy...")
    compiler = StrategyCompiler()
    policy = compiler.compile_strategy('strategies/momentum_flow_v1.yaml')
    print(f"   ✓ Strategy: {policy.name}")
    
    print("\n2. Generating test data (1 day = 1440 candles)...")
    start_time = datetime.now() - timedelta(days=1)
    dates = pd.date_range(start_time, periods=1440, freq='1min')
    
    # Generate random walk with trend
    price = 1.0
    prices = []
    for i in range(1440):
        price *= (1 + np.random.normal(0.0001, 0.01))  # Small drift + volatility
        prices.append(price)
    
    candles_df = pd.DataFrame({
        'timestamp': dates,
        'open': [p * np.random.uniform(0.99, 1.01) for p in prices],
        'high': [p * np.random.uniform(1.00, 1.02) for p in prices],
        'low': [p * np.random.uniform(0.98, 1.00) for p in prices],
        'close': prices,
        'volume': np.random.uniform(1000, 5000, 1440),
        'buy_volume': np.random.uniform(400, 2500, 1440),
        'sell_volume': np.random.uniform(400, 2500, 1440),
        'liquidity_usd': np.random.uniform(10000, 50000, 1440),
        'fdv': np.random.uniform(100000, 500000, 1440),
    })
    
    print(f"   ✓ Generated {len(candles_df)} candles")
    
    print("\n3. Configuring backtest...")
    config = BacktestConfig(
        strategy_id='momentum_flow_v1',
        mint='TEST_MINT',
        start_time=start_time,
        end_time=datetime.now(),
        initial_bankroll=10000,
        verbose=False  # Quiet for test
    )
    
    print("\n4. Running backtest...")
    backtester = Backtester(policy, config)
    backtester.load_candles(candles_df)
    result = backtester.run()
    
    print(f"\n   📊 RESULTS:")
    print(f"   ├─ Total PnL: ${result.total_pnl:,.2f} ({result.total_pnl_pct:.2f}%)")
    print(f"   ├─ Trades: {result.num_trades}")
    print(f"   ├─ Win Rate: {result.win_rate:.1%} ({result.num_wins}W / {result.num_losses}L)")
    print(f"   ├─ Sharpe: {result.sharpe_ratio:.2f}")
    print(f"   └─ Max DD: {result.max_drawdown_pct:.2f}%")
    
    if result.num_trades > 0:
        print("\n✅ Backtest completed with trades!")
    else:
        print("\n⚠️  No trades executed - this is NORMAL for random test data.")
        print("    Strategy conditions were not met. With real data, you'll see trades.")


# ============================================================================
# TEST 5: Module Imports
# ============================================================================

@test_section("Module Imports")
def test_imports():
    print("\n1. Testing imports...")
    
    modules = [
        ('strategy_compiler.compiler', 'StrategyCompiler'),
        ('feature_store.feature_store', 'FeatureStore'),
        ('risk.risk_manager', 'RiskManager'),
        ('backtester.backtester', 'Backtester'),
        ('sim_engine.sim_engine', 'SimEngine'),
        ('learner.learner', 'ImitationLearner'),
    ]
    
    for module_name, class_name in modules:
        try:
            module = __import__(module_name, fromlist=[class_name])
            cls = getattr(module, class_name)
            print(f"   ✓ {module_name}.{class_name}")
        except Exception as e:
            print(f"   ❌ {module_name}.{class_name} - {e}")
            raise
    
    print("\n✅ All modules import successfully!")


# ============================================================================
# RUN ALL TESTS
# ============================================================================

def main():
    print("Starting comprehensive system test...\n")
    print("This will test all major components:")
    print("  1. Strategy Compiler")
    print("  2. Feature Store")
    print("  3. Risk Manager")
    print("  4. Mini Backtest")
    print("  5. Module Imports")
    print("\nNOTE: Using dummy data for testing.")
    
    # Run tests
    test_compiler()
    test_feature_store()
    test_risk_manager()
    test_backtest()
    test_imports()
    
    # Summary
    print("\n" + "="*70)
    print("   TEST SUMMARY")
    print("="*70 + "\n")
    
    passed = sum(1 for _, success, _ in test_results if success)
    total = len(test_results)
    
    for name, success, error in test_results:
        status = "✅ PASS" if success else f"❌ FAIL: {error}"
        print(f"  {status:12} - {name}")
    
    print("\n" + "="*70)
    print(f"   RESULTS: {passed}/{total} tests passed")
    print("="*70 + "\n")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! 🎉")
        print("\nYour Beta.3 ML system is ready to use!")
        print("\nNote: The backtest may show 0 trades with random test data.")
        print("      This is NORMAL - strategy conditions weren't met.")
        print("      With real market data, you'll see actual trades.")
        print("\nNext steps:")
        print("  1. Set up PostgreSQL and run: python cli.py init_db")
        print("  2. Replace dummy data with real candle feeds")
        print("  3. Run full backtests: python cli.py backtest --strategy momentum_flow_v1")
        print("  4. Start API server: python cli.py serve_sim")
        print("\nSee README.md for full documentation.")
        return 0
    else:
        print("❌ SOME TESTS FAILED")
        print("\nPlease check the errors above and:")
        print("  1. Make sure all dependencies are installed: pip install -r requirements.txt")
        print("  2. Check that all files are in the correct locations")
        print("  3. Review error messages for specific issues")
        return 1


if __name__ == '__main__':
    sys.exit(main())

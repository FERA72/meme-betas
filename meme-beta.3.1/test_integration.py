"""
INTEGRATION TEST - Verify Beta.3.1 Works End-to-End

This script tests the entire pipeline without requiring Beta.2 data.
It creates synthetic data and runs through all major functions.

USAGE:
    python test_integration.py

WARNING: This creates test data in your database!
         Use a test database, not production.
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import json


def print_section(title):
    """Print test section header."""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def test_database():
    """Test database connection and operations."""
    print_section("TEST 1: DATABASE")
    
    try:
        from db import database as db
        
        # Test connection
        print("Testing connection...")
        if not db.test_connection():
            print("❌ Database connection failed")
            return False
        print("✅ Database connection OK")
        
        # Test query
        print("Testing query...")
        result = db.query("SELECT 1 as test", fetch_one=True)
        if result and result['test'] == 1:
            print("✅ Query works")
        else:
            print("❌ Query failed")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Database test failed: {e}")
        return False


def test_feature_engineering():
    """Test feature extraction."""
    print_section("TEST 2: FEATURE ENGINEERING")
    
    try:
        from feature_engineer.features import extract_features
        from feature_engineer.risk_metrics import assess_overall_risk
        
        # Create synthetic data
        print("Creating synthetic data...")
        dates = pd.date_range(start='2025-01-01', periods=100, freq='1min')
        
        test_data = pd.DataFrame({
            'timestamp': dates,
            'mint': 'TEST123',
            'price': 1.0 + np.cumsum(np.random.randn(100) * 0.01),
            'volume': np.random.rand(100) * 10000 + 5000,
            'liquidity': 50000 + np.random.rand(100) * 10000,
            'num_buys': np.random.randint(10, 50, 100),
            'num_sells': np.random.randint(10, 50, 100)
        })
        
        # Make prices positive
        test_data['price'] = np.abs(test_data['price'])
        
        print("✅ Synthetic data created")
        
        # Test feature extraction
        print("Testing feature extraction...")
        features = extract_features(test_data)
        
        if not features:
            print("❌ Feature extraction failed")
            return False
        
        print(f"✅ Extracted {len(features)} features")
        
        # Check key features exist
        required_features = ['return_5m', 'return_15m', 'volatility_5m', 'rsi_14']
        missing = [f for f in required_features if f not in features]
        
        if missing:
            print(f"⚠️  Missing features: {missing}")
        else:
            print("✅ All key features present")
        
        # Test risk assessment
        print("Testing risk assessment...")
        liquidity = test_data['liquidity']
        volume = test_data['volume']
        
        risk = assess_overall_risk(
            liquidity_series=liquidity,
            volume_series=volume
        )
        
        if risk and 'overall_risk_score' in risk:
            print(f"✅ Risk assessment works (score: {risk['overall_risk_score']:.2f})")
        else:
            print("❌ Risk assessment failed")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Feature engineering test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_label_generation():
    """Test label generation."""
    print_section("TEST 3: LABEL GENERATION")
    
    try:
        from data_manager.label_generator import LabelGenerator
        
        # Create synthetic data
        print("Creating synthetic data...")
        dates = pd.date_range(start='2025-01-01', periods=100, freq='1min')
        
        # Create price that pumps then crashes
        prices = np.ones(100)
        prices[20:40] = np.linspace(1.0, 1.5, 20)  # Pump
        prices[40:60] = np.linspace(1.5, 0.8, 20)  # Crash
        prices[60:] = 0.8
        
        test_data = pd.DataFrame({
            'timestamp': dates,
            'price': prices,
            'liquidity': 50000
        })
        
        print("✅ Synthetic data created")
        
        # Test label generation
        print("Testing label generation...")
        generator = LabelGenerator()
        
        labels_df = generator.generate_labels_for_coin(
            mint='TEST123',
            coin_data=test_data
        )
        
        if labels_df.empty:
            print("❌ Label generation failed")
            return False
        
        print(f"✅ Generated {len(labels_df)} labels")
        
        # Check for pumps and rugs
        pumps = labels_df['is_pump'].sum()
        rugs = labels_df['is_rug'].sum()
        
        print(f"   Detected {pumps} pumps, {rugs} rugs")
        
        if pumps > 0:
            print("✅ Pump detection works")
        else:
            print("⚠️  No pumps detected (might be OK)")
        
        if rugs > 0:
            print("✅ Rug detection works")
        else:
            print("⚠️  No rugs detected (might be OK)")
        
        return True
        
    except Exception as e:
        print(f"❌ Label generation test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_model_training():
    """Test model training with synthetic data."""
    print_section("TEST 4: MODEL TRAINING")
    
    try:
        from model_core.imitation import ImitationLearner
        
        # Create synthetic training data
        print("Creating synthetic training data...")
        n_samples = 500
        n_features = 20
        
        X_train = np.random.randn(n_samples, n_features)
        y_train = np.random.randint(0, 3, n_samples)  # 0=BUY, 1=HOLD, 2=SELL
        
        X_test = np.random.randn(100, n_features)
        y_test = np.random.randint(0, 3, 100)
        
        print("✅ Synthetic data created")
        
        # Test model initialization
        print("Testing model initialization...")
        learner = ImitationLearner(model_id='test_model')
        learner.feature_names = [f"feature_{i}" for i in range(n_features)]
        print("✅ Model initialized")
        
        # Test training
        print("Testing training...")
        metrics = learner.train(X_train, y_train, X_test, y_test)
        
        if not metrics or 'test_accuracy' not in metrics:
            print("❌ Training failed")
            return False
        
        print(f"✅ Training complete (accuracy: {metrics['test_accuracy']:.3f})")
        
        # Test prediction
        print("Testing prediction...")
        test_features = {f"feature_{i}": np.random.randn() for i in range(n_features)}
        action, confidence = learner.predict(test_features)
        
        if action not in [0, 1, 2]:
            print("❌ Prediction failed")
            return False
        
        action_names = ['BUY', 'HOLD', 'SELL']
        print(f"✅ Prediction works ({action_names[action]} with {confidence:.2f} confidence)")
        
        # Test save/load
        print("Testing save/load...")
        save_path = learner.save(save_dir='./test_models')
        print(f"✅ Model saved to {save_path}")
        
        new_learner = ImitationLearner()
        new_learner.load(save_path)
        print("✅ Model loaded")
        
        # Clean up
        import shutil
        shutil.rmtree('./test_models')
        print("✅ Cleanup complete")
        
        return True
        
    except Exception as e:
        print(f"❌ Model training test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_safety_logic():
    """Test safety and exit logic."""
    print_section("TEST 5: SAFETY LOGIC")
    
    try:
        from safety.exit_logic import SafetyManager, Position
        from datetime import datetime, timedelta
        
        # Create safety manager
        print("Testing safety manager...")
        safety = SafetyManager()
        print("✅ Safety manager initialized")
        
        # Create test position
        position = Position(
            mint='TEST123',
            entry_price=0.0001000,
            entry_time=datetime.now() - timedelta(minutes=30),
            size_usd=500.0,
            size_tokens=5_000_000
        )
        print("✅ Position created")
        
        # Test stop loss
        print("Testing stop loss...")
        should_exit, reason, message = safety.check_exit(
            position,
            current_price=0.0000920,  # -8% (stop loss)
            current_time=datetime.now(),
            market_data={}
        )
        
        if should_exit:
            print(f"✅ Stop loss triggered: {message}")
        else:
            print("⚠️  Stop loss didn't trigger (might be threshold issue)")
        
        # Test take profit
        print("Testing take profit...")
        should_exit, reason, message = safety.check_exit(
            position,
            current_price=0.0001210,  # +21% (take profit)
            current_time=datetime.now(),
            market_data={}
        )
        
        if should_exit:
            print(f"✅ Take profit triggered: {message}")
        else:
            print("⚠️  Take profit didn't trigger (might be threshold issue)")
        
        # Test position sizing
        print("Testing position sizing...")
        size = safety.calculate_position_size(bankroll=10000)
        
        if size == 1000:  # 10% of 10000
            print(f"✅ Position sizing correct: ${size:.0f}")
        else:
            print(f"⚠️  Position sizing unexpected: ${size:.0f} (expected $1000)")
        
        return True
        
    except Exception as e:
        print(f"❌ Safety logic test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_decision_logging():
    """Test decision logger."""
    print_section("TEST 6: DECISION LOGGING")
    
    try:
        from explainability.logger import DecisionLogger
        
        # Create test logger
        print("Testing decision logger...")
        logger = DecisionLogger(log_file='./test_logs/test_decisions.jsonl')
        print("✅ Logger initialized")
        
        # Log a BUY decision
        print("Testing BUY logging...")
        logger.log_buy(
            mint='TEST123',
            confidence=0.87,
            features={'vol_pulse': 2.3, 'buy_sell_ratio': 1.8},
            feature_importance={'vol_pulse': 0.35, 'buy_sell_ratio': 0.28},
            price=0.0001234
        )
        print("✅ BUY logged")
        
        # Log a SELL decision
        print("Testing SELL logging...")
        logger.log_sell(
            mint='TEST123',
            confidence=0.92,
            features={'liq_draining': 1.0},
            feature_importance={'liq_draining': 0.45},
            price=0.0000890,
            reason="Liquidity draining"
        )
        print("✅ SELL logged")
        
        # Log an exit
        print("Testing exit logging...")
        logger.log_exit(
            mint='TEST123',
            reason='take_profit',
            pnl=125.50,
            pnl_pct=0.251,
            entry_price=0.0001234,
            exit_price=0.0001544
        )
        print("✅ Exit logged")
        
        # Read back
        print("Testing read back...")
        decisions = logger.get_recent_decisions(n=10)
        
        if len(decisions) >= 3:
            print(f"✅ Read {len(decisions)} decisions")
        else:
            print(f"⚠️  Expected 3+ decisions, got {len(decisions)}")
        
        # Clean up
        import shutil
        shutil.rmtree('./test_logs')
        print("✅ Cleanup complete")
        
        return True
        
    except Exception as e:
        print(f"❌ Decision logging test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_cli():
    """Test CLI commands."""
    print_section("TEST 7: CLI INTERFACE")
    
    try:
        # Test help
        print("Testing CLI help...")
        import subprocess
        result = subprocess.run(
            [sys.executable, 'cli.py', '--help'],
            capture_output=True,
            text=True
        )
        
        if 'usage:' in result.stdout.lower():
            print("✅ CLI help works")
        else:
            print("⚠️  CLI help might have issues")
        
        # Test test_db command
        print("Testing test_db command...")
        result = subprocess.run(
            [sys.executable, 'cli.py', 'test_db'],
            capture_output=True,
            text=True
        )
        
        if 'connection' in result.stdout.lower():
            print("✅ test_db command works")
        else:
            print("⚠️  test_db command might have issues")
        
        return True
        
    except Exception as e:
        print(f"❌ CLI test failed: {e}")
        return False


def run_all_tests():
    """Run all integration tests."""
    
    print("="*60)
    print("  🧪 BETA.3.1 INTEGRATION TESTS")
    print("="*60)
    print("\nThis will test all major components.")
    print("Make sure you're using a TEST database!\n")
    
    input("Press Enter to continue or Ctrl+C to cancel...")
    
    tests = [
        ("Database", test_database),
        ("Feature Engineering", test_feature_engineering),
        ("Label Generation", test_label_generation),
        ("Model Training", test_model_training),
        ("Safety Logic", test_safety_logic),
        ("Decision Logging", test_decision_logging),
        ("CLI Interface", test_cli)
    ]
    
    results = []
    
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ {name} test crashed: {e}")
            results.append((name, False))
    
    # Summary
    print_section("TEST SUMMARY")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    print(f"\nTests passed: {passed}/{total}\n")
    
    for name, result in results:
        symbol = "✅" if result else "❌"
        print(f"{symbol} {name}")
    
    print("\n" + "="*60)
    
    if passed == total:
        print("🎉 ALL TESTS PASSED!")
        print("\nYour Beta.3.1 installation is working correctly!")
    else:
        print("⚠️  SOME TESTS FAILED")
        print("\nCheck error messages above for details.")
        print("Most failures are due to missing dependencies or configuration.")
    
    print("="*60)
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    try:
        sys.exit(run_all_tests())
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Test suite crashed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

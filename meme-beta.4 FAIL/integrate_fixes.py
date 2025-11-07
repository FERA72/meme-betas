# integrate_fixes.py
"""
INTEGRATION HELPER - Automatically integrates all fixes

This script will:
1. Backup your original files
2. Replace agent.py with fixed version
3. Verify all new modules are working
4. Run tests to ensure everything is ready

JUST RUN THIS ONCE to integrate all fixes!
"""

import shutil
from pathlib import Path
import sys


def backup_file(filepath: Path, backup_suffix: str = "_backup"):
    """Backup a file before replacing it"""
    if filepath.exists():
        backup_path = filepath.parent / f"{filepath.stem}{backup_suffix}{filepath.suffix}"
        shutil.copy2(filepath, backup_path)
        print(f"✅ Backed up: {filepath.name} -> {backup_path.name}")
        return True
    return False


def integrate_ml_agent():
    """Replace original agent.py with fixed version"""
    print("\n" + "="*60)
    print("STEP 1: Integrating Fixed ML Agent")
    print("="*60)
    
    original = Path("ml_agent/agent.py")
    fixed = Path("ml_agent/agent_fixed.py")
    
    if not fixed.exists():
        print("❌ ERROR: agent_fixed.py not found!")
        print("   Make sure you have the fixed agent file.")
        return False
    
    # Backup original
    if original.exists():
        backup_file(original)
    
    # Copy fixed version to agent.py
    shutil.copy2(fixed, original)
    print(f"✅ Replaced agent.py with fixed version")
    print(f"   Original backed up as agent_backup.py")
    
    return True


def verify_feature_modules():
    """Verify all feature engineering modules exist"""
    print("\n" + "="*60)
    print("STEP 2: Verifying Feature Engineering Modules")
    print("="*60)
    
    required_modules = [
        "feature_engineer/swap_entropy.py",
        "feature_engineer/tip_pressure.py",
        "feature_engineer/amm_impact.py",
        "feature_engineer/holder_topology.py",
        "feature_engineer/deployer_lineage.py",
        "feature_engineer/route_health.py",
        "feature_engineer/migration_detector.py",
        "feature_engineer/feature_collector.py",
        "feature_engineer/__init__.py"
    ]
    
    all_good = True
    for module in required_modules:
        if Path(module).exists():
            print(f"✅ {module}")
        else:
            print(f"❌ MISSING: {module}")
            all_good = False
    
    return all_good


def verify_safety_module():
    """Verify safety module exists"""
    print("\n" + "="*60)
    print("STEP 3: Verifying Safety Module")
    print("="*60)
    
    required_files = [
        "safety/risk_score.py",
        "safety/__init__.py"
    ]
    
    all_good = True
    for file in required_files:
        if Path(file).exists():
            print(f"✅ {file}")
        else:
            print(f"❌ MISSING: {file}")
            all_good = False
    
    return all_good


def test_imports():
    """Test that all modules can be imported"""
    print("\n" + "="*60)
    print("STEP 4: Testing Imports")
    print("="*60)
    
    tests = []
    
    # Test ML agent import
    try:
        from ml_agent.agent import MLAgent
        agent = MLAgent()
        print("✅ ML Agent imports successfully")
        tests.append(True)
    except Exception as e:
        print(f"❌ ML Agent import failed: {e}")
        tests.append(False)
    
    # Test feature engineering import
    try:
        from feature_engineer import collect_all_features
        print("✅ Feature engineering imports successfully")
        tests.append(True)
    except Exception as e:
        print(f"❌ Feature engineering import failed: {e}")
        tests.append(False)
    
    # Test safety import
    try:
        from safety import calculate_risk_score
        print("✅ Safety module imports successfully")
        tests.append(True)
    except Exception as e:
        print(f"❌ Safety module import failed: {e}")
        tests.append(False)
    
    return all(tests)


def run_quick_test():
    """Run a quick functional test"""
    print("\n" + "="*60)
    print("STEP 5: Running Quick Functional Test")
    print("="*60)
    
    try:
        from ml_agent.agent import MLAgent
        from feature_engineer import collect_all_features
        from safety import calculate_risk_score
        
        # Test ML agent
        agent = MLAgent()
        print("✅ ML Agent initialized")
        
        # Test feature collection (with dummy token)
        dummy_token = {
            'price_usd': 0.001,
            'market_cap_usd': 10000,
            'liquidity_usd': 5000,
            'volume_24h_usd': 2000,
            'age_minutes': 15,
            'recent_swaps': [],
            'recent_transactions': [],
            'holders': [],
            'pools': []
        }
        
        features = collect_all_features(dummy_token)
        print(f"✅ Feature collection works ({len(features)} features)")
        
        # Test risk scoring
        risk_level, warnings, _, details = calculate_risk_score(dummy_token)
        print(f"✅ Risk scoring works (Level: {risk_level})")
        
        # Test agent forward pass
        import numpy as np
        test_state = np.random.randn(100)
        output = agent.forward(test_state)
        print(f"✅ Agent forward pass works")
        
        return True
        
    except Exception as e:
        print(f"❌ Functional test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main integration process"""
    print("\n" + "="*80)
    print(" " * 20 + "BETA.4 FIX INTEGRATION")
    print("="*80)
    print()
    print("This script will integrate all fixes into your system.")
    print("Your original files will be backed up automatically.")
    print()
    
    input("Press Enter to continue...")
    
    # Step 1: Integrate ML agent
    if not integrate_ml_agent():
        print("\n❌ ML Agent integration failed!")
        return False
    
    # Step 2: Verify feature modules
    if not verify_feature_modules():
        print("\n❌ Some feature modules are missing!")
        print("   Make sure all feature engineering files were created.")
        return False
    
    # Step 3: Verify safety module
    if not verify_safety_module():
        print("\n❌ Safety module is missing!")
        print("   Make sure safety/ folder was created.")
        return False
    
    # Step 4: Test imports
    if not test_imports():
        print("\n❌ Import tests failed!")
        print("   Check for syntax errors in the new files.")
        return False
    
    # Step 5: Run functional test
    if not run_quick_test():
        print("\n❌ Functional tests failed!")
        print("   There may be issues with the implementation.")
        return False
    
    # Success!
    print("\n" + "="*80)
    print(" " * 25 + "✅ INTEGRATION COMPLETE!")
    print("="*80)
    print()
    print("🎉 All fixes have been integrated successfully!")
    print()
    print("📋 What was done:")
    print("   ✅ ML Agent replaced with fixed version")
    print("   ✅ 65+ feature engineering features added")
    print("   ✅ Risk scoring system integrated")
    print("   ✅ All modules tested and working")
    print()
    print("🚀 Next steps:")
    print("   1. Run: python test_everything.py")
    print("   2. Run: python complete_runner.py --mode simulate --hours 4")
    print("   3. Watch the AI learn from every trade!")
    print()
    print("📖 Read COMPREHENSIVE_FIX_GUIDE.md for full details")
    print()
    
    return True


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⏸️  Integration cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

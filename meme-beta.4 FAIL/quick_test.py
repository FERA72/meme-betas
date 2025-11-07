# quick_test.py
"""
Quick test to verify system is working

Run this first before full simulation
"""

import asyncio
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from scanner.integrated_scanner import IntegratedScanner
from live_engine.trading_engine import TradingEngine
from live_engine.dashboard import Dashboard
from ml_agent.agent import ContinuousLearningAgent


async def test_scanner():
    print("\n🧪 Testing Scanner...")
    scanner = IntegratedScanner()
    await scanner.initialize()
    
    tokens = await scanner.scan()
    print(f"✅ Scanner works! Found {len(tokens)} tokens")
    
    if tokens:
        t = tokens[0]
        print(f"   Example: {t.get('symbol', 'UNKNOWN')} @ {t.get('bonding_curve_progress', 0):.1f}%")
    
    await scanner.close()


def test_agent():
    print("\n🧪 Testing ML Agent...")
    agent = ContinuousLearningAgent()
    
    import numpy as np
    state = {'bonding_curve_progress': 25, 'age_minutes': 10}
    action, conf, details = agent.decide_action(state, None)
    
    print(f"✅ Agent works! Decision: {action}, Confidence: {conf:.2f}")


def test_engine():
    print("\n🧪 Testing Trading Engine...")
    engine = TradingEngine(bankroll=50, mode='simulate', database=None)
    
    stats = engine.get_stats()
    print(f"✅ Engine works! Bankroll: ${stats['bankroll']:.2f}")


def test_dashboard():
    print("\n🧪 Testing Dashboard...")
    engine = TradingEngine(bankroll=50, mode='simulate', database=None)
    dashboard = Dashboard(engine, None)
    
    dashboard.display()
    print("\n✅ Dashboard works!")


async def main():
    print("=" * 80)
    print("🔧 BETA.4 SYSTEM TEST")
    print("=" * 80)
    
    try:
        # Test components
        await test_scanner()
        test_agent()
        test_engine()
        test_dashboard()
        
        print("\n" + "=" * 80)
        print("✅ ALL TESTS PASSED!")
        print("=" * 80)
        print("\n🎯 Next step:")
        print("   python complete_runner.py --mode simulate --hours 1")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

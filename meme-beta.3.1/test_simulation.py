"""
TEST SIMULATION - Verify strategy simulator works

This tests the simulation on your current database data.

USAGE:
    python test_simulation.py
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

print("=" * 80)
print("🧪 TESTING STRATEGY SIMULATION")
print("=" * 80)

print("\n📊 This will:")
print("   1. Load your historical data")
print("   2. Simulate 5 strategies")
print("   3. Show how many examples generated")
print("   4. Show entry outcomes")

print("\n⏳ Running simulation...")
print()

from strategy_simulator import simulate_strategies

try:
    # Test with 1 day first
    examples = simulate_strategies(days=1)
    
    if not examples:
        print("\n❌ No examples generated!")
        print("\n🔍 Possible reasons:")
        print("   1. No data in database")
        print("   2. Market cap missing in data")
        print("   3. Not enough token snapshots")
        
        print("\n💡 Solutions:")
        print("   1. Run scanner to collect data: python scanner/main.py")
        print("   2. Check database has token_features with market_cap")
        sys.exit(1)
    
    # Success!
    print("\n" + "=" * 80)
    print("✅ SIMULATION WORKS!")
    print("=" * 80)
    
    import pandas as pd
    df = pd.DataFrame(examples)
    
    print(f"\n📊 Generated {len(examples)} training examples")
    
    # Show action distribution
    print(f"\n📊 Actions Generated:")
    for action in ['BUY', 'HOLD', 'SELL_25', 'SELL_50', 'SELL_100']:
        count = (df['action'] == action).sum()
        pct = count / len(df) * 100
        print(f"   {action:12s}: {count:4d} ({pct:5.1f}%)")
    
    # Show BUY outcomes
    buy_examples = df[df['action'] == 'BUY']
    
    if len(buy_examples) > 0:
        print(f"\n📊 Entry Analysis (BUY actions):")
        print(f"   Total entries: {len(buy_examples)}")
        print(f"   Score range: {buy_examples['score'].min():.1f} - {buy_examples['score'].max():.1f}")
        print(f"   Avg score: {buy_examples['score'].mean():.1f}")
        
        # Outcome quality
        good_entries = (buy_examples['outcome_quality'] >= 6).sum()
        bad_entries = len(buy_examples) - good_entries
        
        print(f"\n📊 Entry Outcomes:")
        print(f"   Good entries (profitable): {good_entries} ({good_entries/len(buy_examples)*100:.1f}%)")
        print(f"   Bad entries (unprofitable): {bad_entries} ({bad_entries/len(buy_examples)*100:.1f}%)")
        
        # Show some examples
        print(f"\n📋 Sample Good Entry:")
        good = buy_examples[buy_examples['outcome_quality'] >= 8].head(1)
        if len(good) > 0:
            row = good.iloc[0]
            print(f"   Score: {row['score']:.1f}")
            print(f"   Liquidity: ${row['liq_usd']:,.0f}")
            print(f"   Age: {row['age_min']:.0f} min")
            print(f"   MC: ${row['market_cap']:,.0f}")
            future_gain = ((row['future_max_mc'] - row['market_cap']) / row['market_cap'] * 100)
            print(f"   Future max gain: +{future_gain:.1f}%")
        
        print(f"\n📋 Sample Bad Entry:")
        bad = buy_examples[buy_examples['outcome_quality'] <= 4].head(1)
        if len(bad) > 0:
            row = bad.iloc[0]
            print(f"   Score: {row['score']:.1f}")
            print(f"   Liquidity: ${row['liq_usd']:,.0f}")
            print(f"   Age: {row['age_min']:.0f} min")
            print(f"   MC: ${row['market_cap']:,.0f}")
            future_change = ((row['future_max_mc'] - row['market_cap']) / row['market_cap'] * 100)
            print(f"   Future change: {future_change:+.1f}%")
    
    print("\n" + "=" * 80)
    print("✅ TEST PASSED!")
    print("=" * 80)
    
    print(f"\n🎯 Next Steps:")
    print(f"   1. Run full training:")
    print(f"      python quick_start.py --days 7")
    print(f"\n   2. Or train manually:")
    print(f"      python train_autonomous.py --days 7")
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
    
    print(f"\n💡 Debug Info:")
    print(f"   Check if database has data:")
    print(f"   - token_features table")
    print(f"   - market_cap column populated")
    print(f"   - created_at timestamps")
    
    sys.exit(1)

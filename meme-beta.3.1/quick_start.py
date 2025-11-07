"""
QUICK START - Train and Run Autonomous Agent

This script does everything in one command:
1. Simulates strategies on historical data
2. Trains ML model
3. Runs autonomous trading

USAGE:
    python quick_start.py --days 7
"""

import sys
import argparse
from pathlib import Path

# Run strategy simulation
print("=" * 80)
print("STEP 1: SIMULATING STRATEGIES")
print("=" * 80)

from strategy_simulator import simulate_strategies

parser = argparse.ArgumentParser()
parser.add_argument('--days', type=int, default=7, help='Days of data')
parser.add_argument('--skip-training', action='store_true', help='Skip training, use existing model')
parser.add_argument('--model-id', type=str, default=None, help='Model ID to use (if skipping training)')
args = parser.parse_args()

# Generate training data
print(f"\nGenerating training data from {args.days} days...")
examples = simulate_strategies(days=args.days)

if not examples or len(examples) < 20:
    print(f"\n❌ Not enough examples generated: {len(examples)}")
    print("\n💡 Solutions:")
    print("   1. Run scanner to collect more data")
    print("   2. Try more days: --days 14")
    sys.exit(1)

print(f"\n✅ Generated {len(examples)} training examples")

# Train model
if not args.skip_training:
    print("\n" + "=" * 80)
    print("STEP 2: TRAINING ML MODEL")
    print("=" * 80)
    
    import pandas as pd
    from model_core.autonomous_agent import AutonomousAgent
    
    examples_df = pd.DataFrame(examples)
    
    agent = AutonomousAgent()
    
    try:
        X_train, X_test, y_train, y_test = agent.prepare_training_data(examples_df, test_size=0.2)
        metrics = agent.train(X_train, y_train, X_test, y_test)
        save_path = agent.save()
        
        model_id = agent.model_id
        
        print(f"\n✅ Model trained successfully!")
        print(f"   Model ID: {model_id}")
        print(f"   Accuracy: {metrics['test_accuracy']:.3f}")
        
    except Exception as e:
        print(f"\n❌ Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
else:
    if not args.model_id:
        print("\n❌ Must provide --model-id when using --skip-training")
        sys.exit(1)
    model_id = args.model_id
    print(f"\nUsing existing model: {model_id}")

# Run autonomous trading
print("\n" + "=" * 80)
print("STEP 3: STARTING AUTONOMOUS TRADING")
print("=" * 80)

print(f"\n🚀 Starting autonomous trader with model: {model_id}")
print("   Press Ctrl+C to stop\n")

import asyncio
from run_autonomous import AutonomousTrader

model_path = f"./models/{model_id}"
trader = AutonomousTrader(model_path)

try:
    asyncio.run(trader.run())
except KeyboardInterrupt:
    print("\n\n⏸️  Stopped by user")

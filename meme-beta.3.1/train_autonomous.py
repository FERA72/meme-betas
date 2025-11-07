"""
TRAIN AUTONOMOUS AGENT - Full ML-Driven Training Pipeline

This script:
1. Simulates trading strategies on historical data
2. Generates labeled training examples
3. Trains autonomous ML agent to learn from strategies
4. Saves model for autonomous live trading

USAGE:
    python train_autonomous.py --days 7

The model learns WHEN to enter, WHEN to exit, and HOW MUCH to sell
by studying successful strategy outcomes.
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

import argparse
import pandas as pd
from datetime import datetime

# Our modules
from strategy_simulator import simulate_strategies
from model_core.autonomous_agent import AutonomousAgent


def main():
    """Train autonomous agent from strategy simulations"""
    
    parser = argparse.ArgumentParser(description='Train autonomous trading agent')
    parser.add_argument('--days', type=int, default=7, help='Days of data to simulate')
    parser.add_argument('--model-id', type=str, default=None, help='Custom model ID')
    parser.add_argument('--save-dir', type=str, default='./models', help='Save directory')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("🧠 AUTONOMOUS AGENT TRAINING")
    print("=" * 80)
    print(f"\nConfiguration:")
    print(f"  Data days: {args.days}")
    print(f"  Save directory: {args.save_dir}")
    
    # STEP 1: Simulate strategies to generate training data
    print("\n" + "=" * 80)
    print("[1/3] SIMULATING TRADING STRATEGIES")
    print("=" * 80)
    
    try:
        training_examples = simulate_strategies(days=args.days)
    except Exception as e:
        print(f"\n❌ Strategy simulation failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    if not training_examples or len(training_examples) < 20:
        print(f"\n❌ Not enough training examples!")
        print(f"   Only generated {len(training_examples)} examples (need at least 20)")
        print(f"\n💡 Solutions:")
        print(f"   1. Use more days: --days 14")
        print(f"   2. Collect more scanner data")
        print(f"   3. Run live trading to generate more historical snapshots")
        return 1
    
    # Convert to DataFrame
    examples_df = pd.DataFrame(training_examples)
    
    print(f"\n✅ Generated {len(examples_df)} training examples")
    
    # STEP 2: Initialize and train autonomous agent
    print("\n" + "=" * 80)
    print("[2/3] TRAINING AUTONOMOUS AGENT")
    print("=" * 80)
    
    agent = AutonomousAgent(model_id=args.model_id)
    
    try:
        # Prepare data
        X_train, X_test, y_train, y_test = agent.prepare_training_data(
            examples_df,
            test_size=0.2
        )
        
        # Train
        metrics = agent.train(X_train, y_train, X_test, y_test)
        
    except Exception as e:
        print(f"\n❌ Training failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    # STEP 3: Save model
    print("\n" + "=" * 80)
    print("[3/3] SAVING MODEL")
    print("=" * 80)
    
    try:
        save_path = agent.save(save_dir=args.save_dir)
        print(f"✅ Model saved successfully!")
    except Exception as e:
        print(f"❌ Failed to save model: {e}")
        return 1
    
    # Summary
    print("\n" + "=" * 80)
    print("✅ TRAINING COMPLETE")
    print("=" * 80)
    
    print(f"\nModel ID: {agent.model_id}")
    print(f"Train Accuracy: {metrics['train_accuracy']:.3f}")
    if metrics['test_samples'] > 0:
        print(f"Test Accuracy: {metrics['test_accuracy']:.3f}")
    print(f"Training Examples: {metrics['train_samples']}")
    print(f"Test Examples: {metrics['test_samples']}")
    print(f"Features Used: {metrics['num_features']}")
    print(f"Action Classes: {metrics['num_classes']}")
    
    print(f"\nModel saved to: {save_path}")
    
    print(f"\n🎯 Next Steps:")
    print(f"   1. Test the model:")
    print(f"      python test_agent.py --model-id {agent.model_id}")
    print(f"   2. Run autonomous trading:")
    print(f"      python run_autonomous.py --model-id {agent.model_id}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
EVALUATION SCRIPT - Evaluate Model Performance

This script evaluates a trained model on test data.

USAGE:
    python scripts/evaluate_model.py --model-id imitation_20250110_v1 --days 7

WHAT IT DOES:
1. Loads trained model
2. Gets test data from database
3. Runs simulation on test period
4. Calculates performance metrics
5. Generates report

COMING SOON - Full implementation
For now, use the basic simulator in sim_engine/simulator.py
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

import argparse
from datetime import datetime, timedelta

# Our modules
from model_core.imitation import ImitationLearner
from sim_engine.simulator import BasicSimulator
from db import database as db


def main():
    parser = argparse.ArgumentParser(description='Evaluate model performance')
    parser.add_argument('--model-id', required=True, help='Model to evaluate')
    parser.add_argument('--days', type=int, default=7, help='Days of test data')
    parser.add_argument('--bankroll', type=float, default=10000, help='Initial bankroll')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("📊 MODEL EVALUATION")
    print("=" * 80)
    print(f"\nModel: {args.model_id}")
    print(f"Test period: {args.days} days")
    print(f"Bankroll: ${args.bankroll:,.0f}")
    
    # Step 1: Load model
    print("\n[1/3] Loading model...")
    
    model_info = db.get_model(args.model_id)
    
    if not model_info:
        print(f"❌ Model not found: {args.model_id}")
        print("\nAvailable models:")
        models = db.get_all_models()
        for m in models:
            print(f"  - {m['model_id']}")
        return 1
    
    model = ImitationLearner()
    model_path = model_info['model_path']
    
    try:
        model.load(model_path)
        print(f"✅ Model loaded from: {model_path}")
    except Exception as e:
        print(f"❌ Failed to load model: {e}")
        return 1
    
    # Step 2: Load test data
    print("\n[2/3] Loading test data...")
    
    end_time = datetime.now()
    start_time = end_time - timedelta(days=args.days)
    
    # Get features for test period
    features = db.get_features(
        start_time=start_time,
        end_time=end_time,
        limit=10000
    )
    
    if not features:
        print(f"❌ No test data found for period")
        return 1
    
    import pandas as pd
    test_data = pd.DataFrame(features)
    
    print(f"✅ Loaded {len(test_data)} feature records")
    print(f"   Time range: {test_data['timestamp'].min()} to {test_data['timestamp'].max()}")
    
    # Step 3: Run simulation
    print("\n[3/3] Running simulation...")
    
    simulator = BasicSimulator(
        model=model,
        initial_bankroll=args.bankroll
    )
    
    simulator.run(test_data)
    
    print("\n✅ Evaluation complete!")
    print(f"\nDecision logs: logs/decisions.jsonl")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

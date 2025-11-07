"""
LIVE SIMULATION SCRIPT - Run Paper Trading

This script runs a live simulation (paper trading) with a trained model.

USAGE:
    python scripts/simulate_live.py --model-id imitation_20250110_v1 --bankroll 10000

WHAT IT DOES:
1. Loads trained model
2. Connects to live data feed
3. Makes decisions in real-time
4. Tracks positions and PnL
5. Logs all decisions

COMING SOON - Full live data integration
For now, use evaluate_model.py to test on historical data
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

import argparse
import time
from datetime import datetime

# Our modules
from model_core.imitation import ImitationLearner
from sim_engine.simulator import BasicSimulator
from db import database as db


def main():
    parser = argparse.ArgumentParser(description='Run live simulation')
    parser.add_argument('--model-id', required=True, help='Model to use')
    parser.add_argument('--bankroll', type=float, default=10000, help='Initial bankroll')
    parser.add_argument('--duration', type=int, default=3600, help='Duration in seconds')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("🚀 LIVE SIMULATION")
    print("=" * 80)
    print(f"\nModel: {args.model_id}")
    print(f"Bankroll: ${args.bankroll:,.0f}")
    print(f"Duration: {args.duration}s ({args.duration/60:.0f} minutes)")
    
    # Load model
    print("\nLoading model...")
    
    model_info = db.get_model(args.model_id)
    
    if not model_info:
        print(f"❌ Model not found: {args.model_id}")
        return 1
    
    model = ImitationLearner()
    
    try:
        model.load(model_info['model_path'])
        print(f"✅ Model loaded")
    except Exception as e:
        print(f"❌ Failed to load model: {e}")
        return 1
    
    # Initialize simulator
    simulator = BasicSimulator(
        model=model,
        initial_bankroll=args.bankroll
    )
    
    print("\n" + "=" * 80)
    print("⚠️  LIVE DATA FEED NOT YET IMPLEMENTED")
    print("=" * 80)
    print("\nFor now, use one of these alternatives:")
    print("\n1. Test on historical data:")
    print(f"   python scripts/evaluate_model.py --model-id {args.model_id} --days 7")
    print("\n2. Integrate with Beta.2's live feed:")
    print("   (Coming in next version)")
    print("\n3. Manual testing:")
    print("   Use sim_engine/simulator.py with your own data")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

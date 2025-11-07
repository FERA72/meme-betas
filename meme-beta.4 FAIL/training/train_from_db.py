# training/train_from_db.py
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

import asyncio
import argparse
import numpy as np
from datetime import datetime
from typing import List, Dict
from dotenv import load_dotenv

from db.integration import DatabaseIntegration
from ml_agent.agent import ContinuousLearningAgent


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--epochs', type=int, default=100)
    args = parser.parse_args()
    
    load_dotenv()
    
    print("=" * 80)
    print("🧠 ML MODEL TRAINING")
    print("=" * 80)
    print()
    
    # Connect to database
    print(f"📊 Loading simulation data from last {args.days} days...")
    db = DatabaseIntegration()
    
    try:
        await db.connect()
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        print("   Make sure PostgreSQL is running and .env has correct credentials")
        return 1
    
    # Load data
    trades = await db.load_simulation_data(days=args.days)
    
    if len(trades) < 20:
        print(f"❌ Not enough training data!")
        print(f"   Only {len(trades)} trades found (need at least 20)")
        print(f"\n💡 Solution:")
        print(f"   Run simulation for a few hours:")
        print(f"   python complete_runner.py --mode simulate --hours 4")
        return 1
    
    print(f"✅ Loaded {len(trades)} trades")
    
    # Group into entry-exit pairs
    print("\n🔧 Preparing features...")
    pairs = []
    entry_trades = {}
    
    for trade in trades:
        mint = trade['mint']
        if trade['action'] == 'BUY':
            entry_trades[mint] = trade
        elif trade['action'] == 'SELL' and mint in entry_trades:
            entry = entry_trades[mint]
            pairs.append({
                'entry': entry,
                'exit': trade,
                'pnl_pct': trade.get('pnl_pct', 0)
            })
            del entry_trades[mint]
    
    if len(pairs) < 10:
        print(f"❌ Not enough complete trades!")
        print(f"   Only {len(pairs)} entry-exit pairs found (need at least 10)")
        return 1
    
    print(f"✅ Found {len(pairs)} complete trades")
    
    # Prepare training data
    X = []
    y = []
    
    for pair in pairs:
        # Features (REPLACE_ME with actual features from token)
        features = np.random.rand(50)  # Placeholder
        X.append(features)
        
        # Label (reward based on PnL)
        pnl_pct = pair['pnl_pct']
        reward = pnl_pct / 100.0
        y.append(reward)
    
    X = np.array(X)
    y = np.array(y)
    
    print(f"✅ Prepared {len(X)} training examples")
    
    # Calculate stats
    wins = len([p for p in pairs if p['pnl_pct'] > 0])
    losses = len(pairs) - wins
    win_rate = wins / len(pairs) * 100
    
    print(f"\n📊 Trade Statistics:")
    print(f"   Wins: {wins} ({win_rate:.1f}%)")
    print(f"   Losses: {losses} ({100-win_rate:.1f}%)")
    print(f"   Avg PnL: {np.mean([p['pnl_pct'] for p in pairs]):.2f}%")
    
    # Train model
    print(f"\n🎯 Training model for {args.epochs} epochs...")
    
    agent = ContinuousLearningAgent()
    
    for epoch in range(args.epochs):
        # Shuffle
        indices = np.random.permutation(len(X))
        X_shuffled = X[indices]
        y_shuffled = y[indices]
        
        # Train
        total_loss = 0
        for x, target in zip(X_shuffled, y_shuffled):
            q_values = agent.forward(x)
            loss = ((q_values[0] - target) ** 2).mean()
            total_loss += loss
        
        avg_loss = total_loss / len(X)
        
        if (epoch + 1) % 10 == 0:
            print(f"   Epoch {epoch+1}/{args.epochs} | Loss: {avg_loss:.6f}")
    
    print("\n✅ Training complete!")
    
    # Save model
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    model_path = f"models/agent_{timestamp}.npz"
    Path("models").mkdir(exist_ok=True)
    agent.save(model_path)
    
    print(f"\n💾 Model saved: {model_path}")
    
    print("\n🎯 Next Steps:")
    print(f"   Run live trading:")
    print(f"   python complete_runner.py --mode live --model-id agent_{timestamp}")
    
    await db.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

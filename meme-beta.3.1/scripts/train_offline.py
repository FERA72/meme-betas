"""
TRAINING SCRIPT - Train Imitation Learning Model

This script trains an imitation learning model on Beta.2's historical data.

USAGE:
    python scripts/train_offline.py --days 30 --test-split 0.2

WHAT IT DOES:
1. Loads features and labels from database
2. Splits data chronologically (train/test)
3. Trains XGBoost classifier
4. Evaluates on test set
5. Saves model to disk

ARGUMENTS:
    --days: Number of days of data to use (default: 30)
    --test-split: Fraction for testing (default: 0.2)
    --model-id: Custom model ID (optional)
    --save-dir: Where to save model (default: ./models)
"""

import sys
from pathlib import Path

# Add parent directory to path so we can import our modules
sys.path.append(str(Path(__file__).parent.parent))

import argparse
from datetime import datetime, timedelta
import pandas as pd

# Our modules
from db import database as db
from model_core.imitation import ImitationLearner


def load_training_data(days: int = 30) -> tuple:
    """
    Load features and labels from database.
    
    Args:
        days: Number of days of historical data
        
    Returns:
        (features_df, labels_df)
    """
    print(f"📂 Loading {days} days of data from database...")
    
    # Calculate time range
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)
    
    # ===========================================================================
    # LOAD FEATURES
    # ===========================================================================
    # Load features WITH mint column and timestamp alias
    # The token_features table has 'created_at', so we alias it as 'timestamp'
    print("   Loading features...")
    features_query = """
        SELECT 
            tf.*,
            c.mint,
            c.symbol,
            tf.created_at as timestamp
        FROM token_features tf
        JOIN coins c ON c.id = tf.coin_id
        WHERE tf.created_at >= %s AND tf.created_at <= %s
        ORDER BY tf.created_at ASC
    """
    
    features = db.query(features_query, (start_time, end_time))
    
    if not features:
        print("❌ No features found in database!")
        print("   Make sure you've run:")
        print("   1. Beta.2 to collect data")
        print("   2. ETL to import data")
        print("   3. Feature engineer to compute features")
        return None, None
    
    features_df = pd.DataFrame(features)
    print(f"   ✅ Loaded {len(features_df)} feature records")
    
    # ===========================================================================
    # LOAD LABELS
    # ===========================================================================
    # Load labels WITH mint column and timestamp (using entry_time)
    # The simulation_outcomes table has 'entry_time', so we alias it as 'timestamp'
    print("   Loading labels...")
    labels_query = """
        SELECT 
            so.*,
            c.mint,
            c.symbol,
            so.entry_time as timestamp
        FROM simulation_outcomes so
        JOIN coins c ON c.id = so.coin_id
        WHERE so.entry_time >= %s AND so.entry_time <= %s
        ORDER BY so.entry_time ASC
    """
    
    labels = db.query(labels_query, (start_time, end_time))
    
    if not labels:
        print("❌ No labels found in database!")
        print("   Make sure labels are computed from historical data")
        return None, None
    
    labels_df = pd.DataFrame(labels)
    print(f"   ✅ Loaded {len(labels_df)} label records")
    
    return features_df, labels_df


def main():
    """Main training function."""
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Train imitation learning model')
    parser.add_argument('--days', type=int, default=30, help='Days of data to use')
    parser.add_argument('--test-split', type=float, default=0.2, help='Test set fraction')
    parser.add_argument('--model-id', type=str, default=None, help='Custom model ID')
    parser.add_argument('--save-dir', type=str, default='./models', help='Save directory')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("🧠 IMITATION LEARNING TRAINING")
    print("=" * 80)
    print(f"\nConfiguration:")
    print(f"  Training days: {args.days}")
    print(f"  Test split: {args.test_split}")
    print(f"  Save directory: {args.save_dir}")
    
    # Step 1: Load data
    print("\n[1/4] LOADING DATA")
    print("-" * 80)
    features_df, labels_df = load_training_data(days=args.days)
    
    if features_df is None or labels_df is None:
        print("\n❌ Failed to load data. Exiting.")
        return 1
    
    # ===========================================================================
    # DEBUG: Check columns
    # ===========================================================================
    print(f"\n📋 Feature columns: {features_df.columns.tolist()[:10]}...")
    print(f"📋 Label columns: {labels_df.columns.tolist()[:10]}...")
    
    # Check if both have 'mint' and 'timestamp' columns
    if 'mint' not in features_df.columns:
        print("❌ ERROR: 'mint' column not found in features!")
        return 1
    if 'timestamp' not in features_df.columns:
        print("❌ ERROR: 'timestamp' column not found in features!")
        return 1
    if 'mint' not in labels_df.columns:
        print("❌ ERROR: 'mint' column not found in labels!")
        return 1
    if 'timestamp' not in labels_df.columns:
        print("❌ ERROR: 'timestamp' column not found in labels!")
        return 1
    
    print("✅ Both dataframes have 'mint' and 'timestamp' columns")
    
    # Step 2: Initialize learner
    print("\n[2/4] INITIALIZING LEARNER")
    print("-" * 80)
    learner = ImitationLearner(model_id=args.model_id)
    
    # Step 3: Prepare and train
    print("\n[3/4] PREPARING & TRAINING")
    print("-" * 80)
    
    try:
        # Prepare data
        X_train, X_test, y_train, y_test = learner.prepare_training_data(
            features_df,
            labels_df,
            test_size=args.test_split
        )
        
        # Train model
        metrics = learner.train(X_train, y_train, X_test, y_test)
        
    except Exception as e:
        print(f"\n❌ Training failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    # Step 4: Save model
    print("\n[4/4] SAVING MODEL")
    print("-" * 80)
    
    try:
        save_path = learner.save(save_dir=args.save_dir)
        
        # Save to database registry
        model_data = {
            'model_id': learner.model_id,
            'model_type': 'imitation',
            'version': '1.0.0',
            'training_data_days': args.days,
            'training_samples': metrics['train_samples'],
            'test_samples': metrics['test_samples'],
            'test_accuracy': metrics['test_accuracy'],
            'model_path': save_path,
            'feature_importance': learner.feature_importance,
            'status': 'ACTIVE'
        }
        
        db.save_model(model_data)
        
        print(f"✅ Model saved and registered!")
        
    except Exception as e:
        print(f"⚠️  Model saved to disk but failed to register in database: {e}")
    
    # Summary
    print("\n" + "=" * 80)
    print("✅ TRAINING COMPLETE")
    print("=" * 80)
    print(f"\nModel ID: {learner.model_id}")
    print(f"Test Accuracy: {metrics['test_accuracy']:.3f}")
    print(f"Training Samples: {metrics['train_samples']}")
    print(f"Test Samples: {metrics['test_samples']}")
    print(f"Features Used: {metrics['num_features']}")
    print(f"\nModel saved to: {save_path}")
    print(f"\nNext steps:")
    print(f"  1. Evaluate: python scripts/evaluate_model.py --model-id {learner.model_id}")
    print(f"  2. Simulate: python scripts/simulate_live.py --model-id {learner.model_id}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

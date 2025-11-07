"""
MODEL CORE - Imitation Learning Module (FIXED & ROBUST)

This module implements imitation learning (behavioral cloning).
It learns from profitable behaviors in historical simulation data.

KEY FIXES:
- Flexible time-window matching (handles timestamp mismatches)
- Handles small datasets gracefully
- Dynamically adapts to available classes
- Better error messages and debugging
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime, timedelta
import joblib  # For saving models
from pathlib import Path

# Machine learning
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report
import xgboost as xgb

# Our modules
import sys
sys.path.append(str(Path(__file__).parent.parent))
from db import database as db


class ImitationLearner:
    """
    Imitation Learning Agent - Learns from historical trading outcomes
    """
    
    def __init__(self, model_id: str = None):
        """Initialize the imitation learner"""
        self.model_id = model_id or f"imitation_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.model = None
        self.scaler = None
        self.feature_names = []
        self.feature_importance = {}
        self.num_classes = 3  # Will be adjusted based on data
        
        print(f"🧠 Initialized Imitation Learner: {self.model_id}")
    
    def prepare_training_data(
        self,
        features_df: pd.DataFrame,
        labels_df: pd.DataFrame,
        test_size: float = 0.2
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        Prepare data for training with SMART TIME-BASED MATCHING
        """
        print("📊 Preparing training data...")
        print(f"   Input: {len(features_df)} features, {len(labels_df)} labels")
        
        # =====================================================================
        # CONVERT TIMESTAMPS
        # =====================================================================
        features_df['timestamp'] = pd.to_datetime(features_df['timestamp'])
        labels_df['timestamp'] = pd.to_datetime(labels_df['timestamp'])
        
        # Sort both by timestamp
        features_df = features_df.sort_values('timestamp')
        labels_df = labels_df.sort_values('timestamp')
        
        print(f"   Feature time range: {features_df['timestamp'].min()} to {features_df['timestamp'].max()}")
        print(f"   Label time range: {labels_df['timestamp'].min()} to {labels_df['timestamp'].max()}")
        
        # =====================================================================
        # SMART MERGE: Try increasing time windows until we get enough matches
        # =====================================================================
        merged = None
        tolerance_minutes = [5, 15, 30, 60, 120]  # Try progressively larger windows
        
        for tol_min in tolerance_minutes:
            print(f"   Trying {tol_min}-minute time window...")
            
            test_merge = pd.merge_asof(
                labels_df,
                features_df,
                on='timestamp',
                by='mint',
                direction='nearest',
                tolerance=pd.Timedelta(f'{tol_min} minutes')
            )
            
            # Remove rows where merge failed
            test_merge = test_merge.dropna(subset=['coin_id_y'])
            matches = len(test_merge)
            
            print(f"      → Found {matches} matches")
            
            if matches >= 10:  # Need at least 10 samples
                merged = test_merge
                print(f"   ✅ Using {tol_min}-minute window ({matches} matches)")
                break
        
        # =====================================================================
        # CHECK IF WE HAVE ENOUGH DATA
        # =====================================================================
        if merged is None or len(merged) < 10:
            print("\n❌ ERROR: Not enough matching records!")
            print(f"   Only found {len(merged) if merged is not None else 0} matches")
            print("\n🔍 DEBUGGING INFO:")
            print(f"   Unique mints in features: {features_df['mint'].nunique()}")
            print(f"   Unique mints in labels: {labels_df['mint'].nunique()}")
            print(f"   Common mints: {len(set(features_df['mint']) & set(labels_df['mint']))}")
            
            # Show sample timestamps
            print("\n   Sample feature timestamps:")
            print(features_df[['mint', 'timestamp']].head(3))
            print("\n   Sample label timestamps:")
            print(labels_df[['mint', 'timestamp']].head(3))
            
            raise ValueError(
                f"Cannot train: Only {len(merged) if merged is not None else 0} matching records. "
                f"Need at least 10. Try collecting more data or checking timestamp alignment."
            )
        
        print(f"   ✅ Final dataset: {len(merged)} records")
        
        # =====================================================================
        # CREATE LABELS based on PnL outcomes
        # =====================================================================
        def create_label(row):
            """
            Create action label based on trading outcome
            
            BUY (0): PnL > 15% (good trade - should have entered)
            HOLD (1): -5% <= PnL <= 15% (neutral - could skip)
            SELL (2): PnL < -5% (bad trade - should have avoided)
            """
            pnl_pct = row.get('pnl_pct', 0)
            
            if pd.isna(pnl_pct):
                return 1  # Default to HOLD if unknown
            
            if pnl_pct > 15:
                return 0  # BUY - good trade
            elif pnl_pct < -5:
                return 2  # SELL - bad trade
            else:
                return 1  # HOLD - neutral
        
        merged['action'] = merged.apply(create_label, axis=1)
        
        # Show label distribution
        print(f"\n   📊 Label Distribution:")
        for label, name in [(0, 'BUY (>15%)'), (1, 'HOLD (-5% to 15%)'), (2, 'SELL (<-5%)')]:
            count = (merged['action'] == label).sum()
            pct = (count / len(merged) * 100) if len(merged) > 0 else 0
            print(f"      {name}: {count} ({pct:.1f}%)")
        
        # =====================================================================
        # PREPARE FEATURES
        # =====================================================================
        # Exclude non-feature columns
        exclude_cols = [
            # ID columns
            'id', 'id_x', 'id_y', 'coin_id', 'coin_id_x', 'coin_id_y',
            'mint', 'symbol', 'symbol_x', 'symbol_y',
            # Timestamp columns
            'timestamp', 'created_at', 'entry_time', 'exit_time',
            # Label/outcome columns
            'action', 'entry_price', 'entry_score', 'position_size_usd',
            'exit_price', 'exit_reason', 'pnl_usd', 'pnl_pct',
            'max_profit_pct', 'max_drawdown_pct', 'hold_duration_min',
            'is_win', 'outcome_category',
            # Text columns
            'regime', 'risk_score'
        ]
        
        # Get numeric feature columns only
        feature_cols = [
            col for col in merged.columns 
            if col not in exclude_cols 
            and pd.api.types.is_numeric_dtype(merged[col])
            and not col.startswith('is_')  # Exclude boolean flags
        ]
        
        print(f"\n   📋 Using {len(feature_cols)} features")
        print(f"      First 10: {feature_cols[:10]}")
        
        self.feature_names = feature_cols
        
        # Extract features and labels
        X = merged[feature_cols].values
        y = merged['action'].values
        
        # Handle missing/infinite values
        X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
        
        # =====================================================================
        # CHECK CLASS DISTRIBUTION
        # =====================================================================
        unique_classes = np.unique(y)
        self.num_classes = len(unique_classes)
        
        print(f"\n   📊 Training will use {self.num_classes} classes: {unique_classes}")
        
        if self.num_classes < 2:
            raise ValueError("Need at least 2 different outcome classes to train!")
        
        # =====================================================================
        # SPLIT DATA (chronologically)
        # =====================================================================
        split_idx = int(len(X) * (1 - test_size))
        
        # Ensure at least 1 sample in test set
        if split_idx >= len(X) - 1:
            split_idx = len(X) - 1
        
        X_train = X[:split_idx]
        X_test = X[split_idx:]
        y_train = y[:split_idx]
        y_test = y[split_idx:]
        
        print(f"\n   ✅ Split complete:")
        print(f"      Training: {len(X_train)} samples")
        print(f"      Testing: {len(X_test)} samples")
        
        return X_train, X_test, y_train, y_test
    
    def train(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_test: np.ndarray,
        y_test: np.ndarray
    ) -> Dict[str, float]:
        """
        Train the model with ROBUST handling of edge cases
        """
        print(f"\n🚀 Training {self.model_id}...")
        
        # Check we have enough samples
        if len(X_train) < 2:
            raise ValueError(f"Need at least 2 training samples, got {len(X_train)}")
        
        # Scale features
        print("   Scaling features...")
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test) if len(X_test) > 0 else np.array([])
        
        # Determine actual number of classes in training data
        unique_train_classes = np.unique(y_train)
        num_classes_actual = len(unique_train_classes)
        
        print(f"   Training with {num_classes_actual} classes: {unique_train_classes}")
        
        # Train XGBoost with FLEXIBLE class handling
        print("   Training XGBoost classifier...")
        
        self.model = xgb.XGBClassifier(
            n_estimators=min(100, len(X_train) * 10),  # Adjust based on data size
            max_depth=min(6, int(np.log2(len(X_train)))),  # Prevent overfitting
            learning_rate=0.1,
            objective='multi:softmax' if num_classes_actual > 2 else 'binary:logistic',
            num_class=num_classes_actual,  # Use ACTUAL number of classes
            random_state=42,
            eval_metric='mlogloss' if num_classes_actual > 2 else 'logloss'
        )
        
        # Train model
        if len(X_test) > 0:
            self.model.fit(
                X_train_scaled,
                y_train,
                eval_set=[(X_test_scaled, y_test)],
                verbose=False
            )
        else:
            self.model.fit(X_train_scaled, y_train, verbose=False)
        
        # Get predictions
        y_train_pred = self.model.predict(X_train_scaled)
        y_test_pred = self.model.predict(X_test_scaled) if len(X_test) > 0 else np.array([])
        
        # Calculate metrics
        metrics = {
            'train_accuracy': accuracy_score(y_train, y_train_pred),
            'test_accuracy': accuracy_score(y_test, y_test_pred) if len(y_test) > 0 else 0.0,
            'train_samples': len(y_train),
            'test_samples': len(y_test),
            'num_features': len(self.feature_names),
            'num_classes': num_classes_actual
        }
        
        # Show performance
        print("\n   📊 Performance:")
        print(f"      Train accuracy: {metrics['train_accuracy']:.3f}")
        if len(y_test) > 0:
            print(f"      Test accuracy: {metrics['test_accuracy']:.3f}")
        
        # Feature importance
        self.feature_importance = dict(zip(
            self.feature_names,
            self.model.feature_importances_
        ))
        
        sorted_features = sorted(
            self.feature_importance.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        print("\n   🎯 Top 10 Important Features:")
        for feat, importance in sorted_features[:10]:
            print(f"      {feat}: {importance:.4f}")
        
        print(f"\n✅ Training complete!")
        
        return metrics
    
    def predict(self, features: Dict[str, Any]) -> Tuple[int, float]:
        """Predict action for given features"""
        if self.model is None:
            raise ValueError("Model not trained! Call train() first.")
        
        # Convert features dict to array in correct order
        X = np.array([[features.get(feat, 0.0) for feat in self.feature_names]])
        X = np.nan_to_num(X, nan=0.0)
        
        # Scale
        X_scaled = self.scaler.transform(X)
        
        # Predict
        action = self.model.predict(X_scaled)[0]
        
        # Get confidence
        probabilities = self.model.predict_proba(X_scaled)[0]
        confidence = probabilities[action]
        
        return int(action), float(confidence)
    
    def save(self, save_dir: str = "./models") -> str:
        """Save model to disk"""
        save_path = Path(save_dir) / self.model_id
        save_path.mkdir(parents=True, exist_ok=True)
        
        # Save model
        joblib.dump(self.model, save_path / "model.pkl")
        joblib.dump(self.scaler, save_path / "scaler.pkl")
        
        # Save metadata
        metadata = {
            'model_id': self.model_id,
            'feature_names': self.feature_names,
            'feature_importance': self.feature_importance,
            'num_classes': self.num_classes,
            'model_type': 'imitation',
            'trained_at': datetime.now().isoformat()
        }
        joblib.dump(metadata, save_path / "metadata.pkl")
        
        print(f"✅ Model saved to: {save_path}")
        return str(save_path)
    
    def load(self, load_path: str):
        """Load model from disk"""
        load_path = Path(load_path)
        
        self.model = joblib.load(load_path / "model.pkl")
        self.scaler = joblib.load(load_path / "scaler.pkl")
        
        metadata = joblib.load(load_path / "metadata.pkl")
        self.model_id = metadata['model_id']
        self.feature_names = metadata['feature_names']
        self.feature_importance = metadata['feature_importance']
        self.num_classes = metadata.get('num_classes', 3)
        
        print(f"✅ Model loaded: {self.model_id}")

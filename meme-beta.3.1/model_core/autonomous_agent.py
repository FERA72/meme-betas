"""
AUTONOMOUS ML AGENT - Fully Self-Directed Trading Model

This ML model makes ALL trading decisions:
- When to BUY
- When to HOLD
- When to SELL (and how much: 25%, 50%, or 100%)
- Can re-enter same coin multiple times

ACTION SPACE:
0 = BUY (enter position or add to existing)
1 = HOLD (do nothing, wait)
2 = SELL_25 (sell 25% of position)
3 = SELL_50 (sell 50% of position)
4 = SELL_100 (sell 100% of position, exit)

The model learns these decisions from strategy simulation data.
NO hardcoded rules - pure ML decision making.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime
import joblib
from pathlib import Path

# Machine learning
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, classification_report
import xgboost as xgb

import sys
sys.path.append(str(Path(__file__).parent.parent))
from db import database as db


class AutonomousAgent:
    """
    Fully autonomous ML trading agent
    
    Makes all decisions independently based on learned strategies
    """
    
    # Action mapping
    ACTIONS = {
        0: 'BUY',
        1: 'HOLD',
        2: 'SELL_25',
        3: 'SELL_50',
        4: 'SELL_100'
    }
    
    def __init__(self, model_id: str = None):
        """Initialize the autonomous agent"""
        self.model_id = model_id or f"autonomous_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.model = None
        self.scaler = None
        self.feature_names = []
        self.feature_importance = {}
        
        print(f"🧠 Initialized Autonomous Agent: {self.model_id}")
        print(f"   Action space: {list(self.ACTIONS.values())}")
    
    def prepare_training_data(
        self,
        examples_df: pd.DataFrame,
        test_size: float = 0.2
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        Prepare training data from strategy examples
        
        Args:
            examples_df: DataFrame from strategy simulation
            test_size: Test split fraction
        """
        print("📊 Preparing training data...")
        print(f"   Total examples: {len(examples_df)}")
        
        # Map action strings to integers
        action_map = {v: k for k, v in self.ACTIONS.items()}
        examples_df['action_id'] = examples_df['action'].map(action_map)
        
        # Show action distribution
        print(f"\n   📊 Action Distribution:")
        for action_name, action_id in action_map.items():
            count = (examples_df['action_id'] == action_id).sum()
            pct = count / len(examples_df) * 100 if len(examples_df) > 0 else 0
            print(f"      {action_name}: {count} ({pct:.1f}%)")
        
        # Define features to use
        feature_cols = [
            # Market features
            'score', 'liq_usd', 'market_cap', 'fdv', 'age_min',
            'vol_5m_usd', 'vol_15m_usd',
            'buys_5m', 'sells_5m',
            'holders', 'top5_pct',
            
            # Position features (KEY for exit decisions!)
            'in_position', 'current_pnl_pct', 'time_held_min',
            'amount_remaining', 'peak_profit_pct'
        ]
        
        # Keep only available columns
        feature_cols = [col for col in feature_cols if col in examples_df.columns]
        
        print(f"\n   📋 Using {len(feature_cols)} features")
        print(f"      First 10: {feature_cols[:10]}")
        
        self.feature_names = feature_cols
        
        # Extract features and labels
        X = examples_df[feature_cols].values
        y = examples_df['action_id'].values
        
        # Handle missing/infinite values
        X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
        
        # Chronological split (important for time-series data)
        split_idx = int(len(X) * (1 - test_size))
        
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
        Train the autonomous agent
        
        Uses XGBoost multiclass classifier to learn when to take each action
        """
        print(f"\n🚀 Training {self.model_id}...")
        
        # Scale features
        print("   Scaling features...")
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test) if len(X_test) > 0 else np.array([])
        
        # Determine number of classes
        unique_classes = np.unique(y_train)
        num_classes = len(unique_classes)
        
        print(f"   Training with {num_classes} action classes: {unique_classes}")
        
        # Train XGBoost
        print("   Training XGBoost classifier...")
        
        self.model = xgb.XGBClassifier(
            n_estimators=200,  # More trees for better learning
            max_depth=8,       # Deeper trees for complex strategies
            learning_rate=0.05,  # Slower learning for stability
            objective='multi:softmax',
            num_class=num_classes,
            random_state=42,
            eval_metric='mlogloss',
            subsample=0.8,     # Prevent overfitting
            colsample_bytree=0.8
        )
        
        # Train
        if len(X_test) > 0:
            self.model.fit(
                X_train_scaled,
                y_train,
                eval_set=[(X_test_scaled, y_test)],
                verbose=False
            )
        else:
            self.model.fit(X_train_scaled, y_train, verbose=False)
        
        # Evaluate
        y_train_pred = self.model.predict(X_train_scaled)
        y_test_pred = self.model.predict(X_test_scaled) if len(X_test) > 0 else np.array([])
        
        metrics = {
            'train_accuracy': accuracy_score(y_train, y_train_pred),
            'test_accuracy': accuracy_score(y_test, y_test_pred) if len(y_test) > 0 else 0.0,
            'train_samples': len(y_train),
            'test_samples': len(y_test),
            'num_features': len(self.feature_names),
            'num_classes': num_classes
        }
        
        print(f"\n   📊 Performance:")
        print(f"      Train accuracy: {metrics['train_accuracy']:.3f}")
        if len(y_test) > 0:
            print(f"      Test accuracy: {metrics['test_accuracy']:.3f}")
        
        # Show per-action performance
        if len(y_test) > 0:
            print(f"\n   📋 Per-Action Performance:")
            report = classification_report(
                y_test,
                y_test_pred,
                target_names=[self.ACTIONS[i] for i in unique_classes],
                digits=3,
                zero_division=0
            )
            print(report)
        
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
        
        print(f"\n   🎯 Top 10 Important Features:")
        for feat, importance in sorted_features[:10]:
            print(f"      {feat}: {importance:.4f}")
        
        print(f"\n✅ Training complete!")
        
        return metrics
    
    def decide_action(
        self,
        market_features: Dict[str, Any],
        position_state: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, float]:
        """
        Decide what action to take (FULLY AUTONOMOUS)
        
        Args:
            market_features: Current market conditions
            position_state: Current position state (None if no position)
            
        Returns:
            (action_name, confidence)
            action_name: "BUY", "HOLD", "SELL_25", "SELL_50", "SELL_100"
            confidence: 0.0 to 1.0
        """
        if self.model is None:
            raise ValueError("Model not trained!")
        
        # Combine market features with position state
        features = market_features.copy()
        
        if position_state:
            features.update(position_state)
            features['in_position'] = 1
        else:
            # No position defaults
            features['in_position'] = 0
            features['current_pnl_pct'] = 0
            features['time_held_min'] = 0
            features['amount_remaining'] = 0
            features['peak_profit_pct'] = 0
            features['entry_mc'] = 0
        
        # Convert to array in correct order
        X = np.array([[features.get(feat, 0.0) for feat in self.feature_names]])
        X = np.nan_to_num(X, nan=0.0)
        
        # Scale
        X_scaled = self.scaler.transform(X)
        
        # Predict
        action_id = self.model.predict(X_scaled)[0]
        action_name = self.ACTIONS[action_id]
        
        # Get confidence
        probabilities = self.model.predict_proba(X_scaled)[0]
        confidence = probabilities[action_id]
        
        return action_name, float(confidence)
    
    def save(self, save_dir: str = "./models") -> str:
        """Save model to disk"""
        save_path = Path(save_dir) / self.model_id
        save_path.mkdir(parents=True, exist_ok=True)
        
        joblib.dump(self.model, save_path / "model.pkl")
        joblib.dump(self.scaler, save_path / "scaler.pkl")
        
        metadata = {
            'model_id': self.model_id,
            'model_type': 'autonomous',
            'feature_names': self.feature_names,
            'feature_importance': self.feature_importance,
            'actions': self.ACTIONS,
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
        
        print(f"✅ Model loaded: {self.model_id}")


if __name__ == "__main__":
    print("Testing Autonomous Agent...")
    print("=" * 80)
    
    # This would load strategy simulation data
    print("\n⚠️  Run strategy_simulator.py first to generate training data")

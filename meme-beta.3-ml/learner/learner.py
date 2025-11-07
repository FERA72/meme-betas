# learner/learner.py
"""
Learner - ML model training for strategy improvement

Responsibilities:
- Imitation Learning: Learn from compiled policy's decisions
- Offline RL: Conservative Q-Learning (CQL) on replay buffer
- Online Refinement: Contextual bandit for strategy selection
- Model Registry: Version and track models
- Evaluation: Test models before deployment

Training Pipeline:
1. Imitation Learning Phase:
   - Collect (state, action, confidence) from policy on historical data
   - Train classifier to predict policy actions
   - Goal: Compact model that mimics policy

2. Offline RL Phase:
   - Build replay buffer from past trades
   - Train value function with conservative estimates
   - Goal: Improve beyond imitation baseline

3. Online Refinement Phase:
   - Deploy candidate models in live sim
   - Use bandit algorithm to select best performers
   - Goal: Adapt to changing market conditions

NOTE: This requires scikit-learn and optionally xgboost
Install with: pip install scikit-learn xgboost
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import joblib
import json
import logging
from dataclasses import dataclass

# ML imports
try:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, classification_report
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False
    logging.warning("scikit-learn not installed. Install with: pip install scikit-learn")

try:
    import xgboost as xgb
    HAS_XGBOOST = True
except ImportError:
    HAS_XGBOOST = False
    logging.warning("XGBoost not installed. Install with: pip install xgboost")

# Import our modules
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strategy_compiler.compiler import Policy, MarketContext
from db.schemas import get_connection

logger = logging.getLogger(__name__)


@dataclass
class TrainingConfig:
    """Configuration for model training"""
    model_type: str  # 'imitation', 'cql', 'bandit'
    strategy_id: str
    # Data
    training_runs: List[str]  # Run IDs to train on
    validation_split: float = 0.2
    # Model hyperparameters
    model_params: Dict = None
    # Training
    epochs: int = 100
    batch_size: int = 64
    learning_rate: float = 0.001
    # Saving
    save_path: str = 'models/'
    model_id: Optional[str] = None


@dataclass
class TrainingResult:
    """Results from training"""
    model_id: str
    model_type: str
    model_path: str
    metrics: Dict
    training_time_seconds: float
    num_samples: int


class ImitationLearner:
    """
    Imitation Learning - Learn to mimic a policy.
    
    Process:
    1. Run policy on historical data
    2. Collect (state, action, confidence) tuples
    3. Train classifier: state -> action
    4. Evaluate on held-out data
    
    The trained model can then make faster decisions than the policy.
    """
    
    def __init__(self, policy: Policy, config: TrainingConfig):
        """
        Initialize imitation learner.
        
        Args:
            policy: Policy to imitate
            config: Training configuration
        """
        if not HAS_SKLEARN and not HAS_XGBOOST:
            raise ImportError("Need scikit-learn or XGBoost for imitation learning")
        
        self.policy = policy
        self.config = config
        
        # Model
        self.model = None
        
        logger.info(f"ImitationLearner initialized for {policy.name}")
    
    def collect_demonstrations(
        self,
        candles_df: pd.DataFrame
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Collect demonstration data from policy.
        
        Args:
            candles_df: Historical candle data with features
            
        Returns:
            (X, y) where X is states and y is actions
            
        Actions: 0 = hold, 1 = buy, 2 = sell
        """
        X_list = []  # States (features)
        y_list = []  # Actions
        
        logger.info(f"Collecting demonstrations from {len(candles_df)} candles...")
        
        # Simulate policy on historical data
        in_position = False
        entry_price = None
        
        for idx, row in candles_df.iterrows():
            # Build context
            ctx = self._build_context(row, candles_df, idx, in_position, entry_price)
            
            # Get policy decision
            if not in_position:
                should_enter, confidence, reason = self.policy.should_enter(ctx)
                
                if should_enter:
                    action = 1  # Buy
                    in_position = True
                    entry_price = row['close']
                else:
                    action = 0  # Hold
            else:
                should_exit, reason = self.policy.should_exit(ctx)
                
                if should_exit:
                    action = 2  # Sell
                    in_position = False
                    entry_price = None
                else:
                    action = 0  # Hold
            
            # Extract state features
            state = self._extract_state_features(row)
            
            X_list.append(state)
            y_list.append(action)
        
        X = np.array(X_list)
        y = np.array(y_list)
        
        logger.info(f"Collected {len(X)} demonstrations")
        logger.info(f"Action distribution: Hold={np.sum(y==0)}, Buy={np.sum(y==1)}, Sell={np.sum(y==2)}")
        
        return X, y
    
    def train(self, X: np.ndarray, y: np.ndarray) -> TrainingResult:
        """
        Train imitation model.
        
        Args:
            X: State features (n_samples, n_features)
            y: Actions (n_samples,)
            
        Returns:
            TrainingResult
        """
        start_time = datetime.now()
        
        # Split data
        X_train, X_val, y_train, y_val = train_test_split(
            X, y,
            test_size=self.config.validation_split,
            random_state=42,
            stratify=y  # Preserve class distribution
        )
        
        logger.info(f"Training on {len(X_train)} samples, validating on {len(X_val)} samples")
        
        # Create model
        if HAS_XGBOOST:
            logger.info("Using XGBoost classifier")
            self.model = xgb.XGBClassifier(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42,
                **self.config.model_params if self.config.model_params else {}
            )
        else:
            logger.info("Using RandomForest classifier")
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                **self.config.model_params if self.config.model_params else {}
            )
        
        # Train
        logger.info("Training model...")
        self.model.fit(X_train, y_train)
        
        # Evaluate
        y_pred_train = self.model.predict(X_train)
        y_pred_val = self.model.predict(X_val)
        
        train_acc = accuracy_score(y_train, y_pred_train)
        val_acc = accuracy_score(y_val, y_pred_val)
        
        logger.info(f"Training accuracy: {train_acc:.4f}")
        logger.info(f"Validation accuracy: {val_acc:.4f}")
        
        # Detailed metrics
        val_report = classification_report(y_val, y_pred_val, output_dict=True, zero_division=0)
        
        # Save model
        model_id = self.config.model_id or f"imitation_{self.config.strategy_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        model_path = f"{self.config.save_path}/{model_id}.joblib"
        
        os.makedirs(self.config.save_path, exist_ok=True)
        joblib.dump(self.model, model_path)
        
        logger.info(f"Model saved: {model_path}")
        
        # Training time
        training_time = (datetime.now() - start_time).total_seconds()
        
        metrics = {
            'train_accuracy': float(train_acc),
            'val_accuracy': float(val_acc),
            'classification_report': val_report,
            'num_train_samples': len(X_train),
            'num_val_samples': len(X_val)
        }
        
        return TrainingResult(
            model_id=model_id,
            model_type='imitation',
            model_path=model_path,
            metrics=metrics,
            training_time_seconds=training_time,
            num_samples=len(X)
        )
    
    def _build_context(
        self,
        row: pd.Series,
        df: pd.DataFrame,
        idx: int,
        in_position: bool,
        entry_price: Optional[float]
    ) -> MarketContext:
        """Build MarketContext for a row"""
        # Get features
        features = {col: row[col] for col in df.columns if col not in ['timestamp', 'open', 'high', 'low', 'close', 'volume']}
        indicators = {col: row[col] for col in df.columns if col.startswith(('rsi_', 'bb_', 'macd', 'sma_', 'ema_'))}
        
        unrealized_pnl_pct = None
        if in_position and entry_price:
            unrealized_pnl_pct = ((row['close'] - entry_price) / entry_price) * 100
        
        ctx = MarketContext(
            price_close=row['close'],
            price_open=row['open'],
            price_high=row['high'],
            price_low=row['low'],
            volume_total=row['volume'],
            volume_buy=row.get('buy_volume', row['volume'] * 0.5),
            volume_sell=row.get('sell_volume', row['volume'] * 0.5),
            liquidity_usd=row.get('liquidity_usd', 10000),
            liquidity_fdv=row.get('fdv', 100000),
            liquidity_age_min=row.get('liquidity_age_min', 60),
            indicators=indicators,
            features=features,
            in_position=in_position,
            entry_price=entry_price,
            position_size_usd=None,
            unrealized_pnl_pct=unrealized_pnl_pct,
            hold_time_minutes=None,
            rug_signals_detected=False,
            circuit_breaker_active=False,
            mint='test',
            timestamp=row['timestamp']
        )
        
        return ctx
    
    def _extract_state_features(self, row: pd.Series) -> np.ndarray:
        """
        Extract numeric features from a candle row.
        
        This creates a feature vector for ML models.
        """
        feature_names = [
            'close', 'volume', 'buy_volume', 'sell_volume',
            'rsi_14', 'bb_position', 'macd', 'sma_20', 'vwap_20',
            'return_1', 'return_5', 'volume_spike', 'breakout_5m',
            'liquidity_usd', 'fdv_liq_ratio', 'lp_growth_1h'
        ]
        
        features = []
        for name in feature_names:
            val = row.get(name, 0)
            # Handle NaN
            if pd.isna(val):
                val = 0
            features.append(float(val))
        
        return np.array(features)
    
    def predict(self, state: np.ndarray) -> int:
        """
        Predict action for a state.
        
        Args:
            state: State features
            
        Returns:
            Action: 0=hold, 1=buy, 2=sell
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train() first.")
        
        # Reshape if needed
        if state.ndim == 1:
            state = state.reshape(1, -1)
        
        action = self.model.predict(state)[0]
        return int(action)
    
    def load_model(self, model_path: str):
        """Load a saved model"""
        self.model = joblib.load(model_path)
        logger.info(f"Loaded model from: {model_path}")


class OfflineRLLearner:
    """
    Offline RL - Learn from replay buffer without environment interaction.
    
    Uses Conservative Q-Learning (CQL) or similar offline RL algorithm.
    
    Process:
    1. Build replay buffer from historical trades
    2. Train value function conservatively (avoid overestimation)
    3. Extract improved policy from value function
    
    This is a placeholder implementation. Full offline RL requires:
    - More sophisticated algorithms (CQL, BCQ, etc.)
    - Proper state-action value estimation
    - Conservative regularization
    
    For production, consider using d3rlpy or similar library.
    """
    
    def __init__(self, config: TrainingConfig):
        """Initialize offline RL learner"""
        self.config = config
        self.model = None
        
        logger.info("OfflineRLLearner initialized")
        logger.info("NOTE: This is a simplified implementation.")
        logger.info("For production, use d3rlpy or implement full CQL.")
    
    def build_replay_buffer(self, runs: List[str]) -> pd.DataFrame:
        """
        Build replay buffer from completed runs.
        
        Args:
            runs: List of run IDs
            
        Returns:
            DataFrame with (state, action, reward, next_state, done)
        """
        logger.info(f"Building replay buffer from {len(runs)} runs...")
        
        # Load trades from DB
        conn = get_connection()
        cursor = conn.cursor()
        
        all_data = []
        
        for run_id in runs:
            cursor.execute("""
                SELECT * FROM trades
                WHERE run_id = %s
                ORDER BY timestamp
            """, (run_id,))
            
            columns = [desc[0] for desc in cursor.description]
            trades = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            # Process trades into (s, a, r, s') tuples
            for i in range(len(trades) - 1):
                trade = trades[i]
                next_trade = trades[i + 1]
                
                # Extract state (simplified - would need full features)
                state = [
                    trade['price'],
                    trade['value_usd'],
                    trade.get('pnl_pct', 0)
                ]
                
                # Action: 0=hold, 1=buy, 2=sell
                action = 1 if trade['side'] == 'buy' else 2
                
                # Reward: PnL for sells, 0 otherwise
                reward = trade.get('pnl_usd', 0) if trade['side'] == 'sell' else 0
                
                # Next state
                next_state = [
                    next_trade['price'],
                    next_trade['value_usd'],
                    next_trade.get('pnl_pct', 0)
                ]
                
                # Done flag
                done = trade['side'] == 'sell'
                
                all_data.append({
                    'state': state,
                    'action': action,
                    'reward': reward,
                    'next_state': next_state,
                    'done': done
                })
        
        cursor.close()
        conn.close()
        
        replay_buffer = pd.DataFrame(all_data)
        
        logger.info(f"Replay buffer size: {len(replay_buffer)}")
        
        return replay_buffer
    
    def train(self, replay_buffer: pd.DataFrame) -> TrainingResult:
        """
        Train offline RL model.
        
        This is a placeholder. Full implementation would use:
        - Value function approximation
        - Conservative Q-learning objective
        - Policy extraction
        
        For now, returns dummy result.
        """
        logger.warning("Offline RL training not fully implemented")
        logger.info("For production, integrate d3rlpy or implement full CQL")
        
        # Placeholder metrics
        metrics = {
            'replay_buffer_size': len(replay_buffer),
            'note': 'Placeholder implementation'
        }
        
        model_id = self.config.model_id or f"cql_{self.config.strategy_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        return TrainingResult(
            model_id=model_id,
            model_type='cql',
            model_path='',
            metrics=metrics,
            training_time_seconds=0,
            num_samples=len(replay_buffer)
        )


class BanditLearner:
    """
    Online Bandit Learning - Select best strategy via multi-armed bandit.
    
    Use cases:
    - Select among multiple candidate strategies
    - Balance exploration vs exploitation
    - Adapt to changing market conditions
    
    Algorithms:
    - Thompson Sampling (Bayesian)
    - UCB (Upper Confidence Bound)
    - Epsilon-Greedy
    """
    
    def __init__(self, strategy_ids: List[str], algorithm: str = 'thompson'):
        """
        Initialize bandit learner.
        
        Args:
            strategy_ids: List of candidate strategy IDs
            algorithm: 'thompson', 'ucb', or 'epsilon_greedy'
        """
        self.strategy_ids = strategy_ids
        self.algorithm = algorithm
        
        # Track stats per strategy
        self.counts = {sid: 0 for sid in strategy_ids}  # Number of times selected
        self.rewards = {sid: [] for sid in strategy_ids}  # Rewards received
        
        # For Thompson Sampling (Beta distribution parameters)
        self.alpha = {sid: 1.0 for sid in strategy_ids}  # Successes + 1
        self.beta = {sid: 1.0 for sid in strategy_ids}   # Failures + 1
        
        logger.info(f"BanditLearner initialized with {len(strategy_ids)} strategies")
        logger.info(f"Algorithm: {algorithm}")
    
    def select_strategy(self) -> str:
        """
        Select a strategy to use.
        
        Returns:
            strategy_id
        """
        if self.algorithm == 'thompson':
            return self._thompson_sampling()
        elif self.algorithm == 'ucb':
            return self._ucb()
        elif self.algorithm == 'epsilon_greedy':
            return self._epsilon_greedy()
        else:
            raise ValueError(f"Unknown algorithm: {self.algorithm}")
    
    def _thompson_sampling(self) -> str:
        """Thompson Sampling - sample from Beta distributions"""
        samples = {}
        for sid in self.strategy_ids:
            # Sample from Beta(alpha, beta)
            samples[sid] = np.random.beta(self.alpha[sid], self.beta[sid])
        
        # Select strategy with highest sample
        selected = max(samples, key=samples.get)
        self.counts[selected] += 1
        
        return selected
    
    def _ucb(self, c: float = 2.0) -> str:
        """Upper Confidence Bound"""
        total_counts = sum(self.counts.values())
        
        if total_counts == 0:
            # Random on first round
            selected = np.random.choice(self.strategy_ids)
            self.counts[selected] += 1
            return selected
        
        # Calculate UCB scores
        ucb_scores = {}
        for sid in self.strategy_ids:
            if self.counts[sid] == 0:
                ucb_scores[sid] = float('inf')  # Explore unselected
            else:
                avg_reward = np.mean(self.rewards[sid]) if self.rewards[sid] else 0
                exploration_term = c * np.sqrt(np.log(total_counts) / self.counts[sid])
                ucb_scores[sid] = avg_reward + exploration_term
        
        # Select strategy with highest UCB
        selected = max(ucb_scores, key=ucb_scores.get)
        self.counts[selected] += 1
        
        return selected
    
    def _epsilon_greedy(self, epsilon: float = 0.1) -> str:
        """Epsilon-Greedy"""
        if np.random.random() < epsilon:
            # Explore: random
            selected = np.random.choice(self.strategy_ids)
        else:
            # Exploit: best average reward
            avg_rewards = {}
            for sid in self.strategy_ids:
                if self.rewards[sid]:
                    avg_rewards[sid] = np.mean(self.rewards[sid])
                else:
                    avg_rewards[sid] = 0
            selected = max(avg_rewards, key=avg_rewards.get)
        
        self.counts[selected] += 1
        return selected
    
    def update(self, strategy_id: str, reward: float):
        """
        Update bandit with reward from selected strategy.
        
        Args:
            strategy_id: Strategy that was used
            reward: Reward received (e.g., PnL)
        """
        self.rewards[strategy_id].append(reward)
        
        # Update Beta distribution (for Thompson Sampling)
        if reward > 0:
            self.alpha[strategy_id] += 1  # Success
        else:
            self.beta[strategy_id] += 1   # Failure
        
        logger.info(f"Updated {strategy_id}: reward={reward:.2f}, α={self.alpha[strategy_id]:.1f}, β={self.beta[strategy_id]:.1f}")
    
    def get_stats(self) -> Dict:
        """Get bandit statistics"""
        stats = {}
        for sid in self.strategy_ids:
            avg_reward = np.mean(self.rewards[sid]) if self.rewards[sid] else 0
            stats[sid] = {
                'count': self.counts[sid],
                'avg_reward': avg_reward,
                'total_rewards': len(self.rewards[sid]),
                'alpha': self.alpha[sid],
                'beta': self.beta[sid],
                'win_rate': self.alpha[sid] / (self.alpha[sid] + self.beta[sid])
            }
        
        return stats


if __name__ == '__main__':
    # Test learner
    logging.basicConfig(level=logging.INFO)
    
    print("\n" + "="*60)
    print("Learner Module Loaded")
    print("="*60)
    print("\nComponents:")
    print("  ✓ ImitationLearner - Learn from policy demonstrations")
    print("  ✓ OfflineRLLearner - Train on replay buffer (placeholder)")
    print("  ✓ BanditLearner - Online strategy selection")
    print("\nRequirements:")
    if not HAS_SKLEARN:
        print("  ⚠ scikit-learn not installed")
    else:
        print("  ✓ scikit-learn installed")
    
    if not HAS_XGBOOST:
        print("  ⚠ XGBoost not installed (optional)")
    else:
        print("  ✓ XGBoost installed")

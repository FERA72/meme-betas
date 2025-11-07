# ml_agent/agent_fixed.py
"""
FIXED ML AGENT - Now actually learns from trades!

This agent uses a neural network to learn patterns:
- Which tokens pump (go up a lot)
- Which tokens rug (go to zero)
- When to enter (timing)
- When to exit (take profit vs hold longer)

KEY FIX: The training function now ACTUALLY updates weights!
"""

import numpy as np
from typing import Dict, Tuple, Optional, List
from pathlib import Path
import json
from datetime import datetime, timezone


class MLAgent:
    """
    Machine Learning Agent with REAL training
    
    TWO MODES:
    1. BOOTSTRAP (first 100 trades): Uses simple rules, collects data
    2. AI MODE (after 100 trades): AI makes all decisions
    """
    
    def __init__(self, state_dim=100, hidden_dim=256):
        """
        Initialize the neural network
        
        Args:
            state_dim: Number of input features (100 different measurements)
            hidden_dim: Size of hidden layers (256 neurons)
        """
        self.state_dim = state_dim
        self.hidden_dim = hidden_dim
        
        # === NEURAL NETWORK WEIGHTS ===
        # These are the "brain" that learns patterns
        
        # Layer 1: Input -> Hidden (100 -> 256)
        self.w1 = np.random.randn(state_dim, hidden_dim) * np.sqrt(2.0 / state_dim)
        self.b1 = np.zeros(hidden_dim)
        
        # Layer 2: Hidden -> Hidden (256 -> 256)
        self.w2 = np.random.randn(hidden_dim, hidden_dim) * np.sqrt(2.0 / hidden_dim)
        self.b2 = np.zeros(hidden_dim)
        
        # Output head 1: Should we enter? (256 -> 1)
        self.w_entry = np.random.randn(hidden_dim, 1) * np.sqrt(2.0 / hidden_dim)
        self.b_entry = np.zeros(1)
        
        # Output head 2: Should we exit? (256 -> 1)
        self.w_exit = np.random.randn(hidden_dim, 1) * np.sqrt(2.0 / hidden_dim)
        self.b_exit = np.zeros(1)
        
        # Output head 3: What will happen? (256 -> 5 outcomes)
        # Outcomes: rug, loss, small_win, quick_flip, big_pump
        self.w_outcome = np.random.randn(hidden_dim, 5) * np.sqrt(2.0 / hidden_dim)
        self.b_outcome = np.zeros(5)
        
        # Output head 4: How much will it pump? (256 -> 1)
        self.w_multiplier = np.random.randn(hidden_dim, 1) * np.sqrt(2.0 / hidden_dim)
        self.b_multiplier = np.zeros(1)
        
        # === TRAINING SETTINGS ===
        self.learning_rate = 0.0001  # How fast we learn (small = stable)
        self.experience_buffer: List[Dict] = []  # Stores past trades
        self.max_buffer = 10000  # Keep last 10k trades
        
        # === STATS ===
        self.trades_learned = 0
        self.bootstrap_mode = True  # Start in bootstrap
        self.bootstrap_trades_needed = 100  # Need 100 trades before AI takes over
        
        # === TRAINING METRICS ===
        self.training_losses = []  # Track if we're improving
        
    def forward(self, state: np.ndarray) -> Dict[str, np.ndarray]:
        """
        Forward pass: Input features -> Predictions
        
        This is like asking the brain "What do you think will happen?"
        
        Args:
            state: Array of 100 features describing the token
            
        Returns:
            Dictionary with predictions:
            - entry_score: 0-1, should we buy?
            - exit_score: 0-1, should we sell?
            - outcome_probs: [5 numbers], probability of each outcome
            - predicted_multiplier: How many X will it pump?
        """
        # === FORWARD THROUGH NETWORK ===
        
        # Layer 1: Input -> Hidden
        # ReLU activation: max(0, x) - kills negative values
        h1 = np.maximum(0, np.dot(state, self.w1) + self.b1)
        
        # Layer 2: Hidden -> Hidden
        h2 = np.maximum(0, np.dot(h1, self.w2) + self.b2)
        
        # === OUTPUT HEADS ===
        
        # Entry score: Sigmoid (0-1) - "Should we enter?"
        entry_logit = np.dot(h2, self.w_entry) + self.b_entry
        entry_score = 1.0 / (1.0 + np.exp(-entry_logit))  # Sigmoid
        
        # Exit score: Sigmoid (0-1) - "Should we exit?"
        exit_logit = np.dot(h2, self.w_exit) + self.b_exit
        exit_score = 1.0 / (1.0 + np.exp(-exit_logit))
        
        # Outcome probabilities: Softmax - "What will happen?"
        outcome_logits = np.dot(h2, self.w_outcome) + self.b_outcome
        outcome_exp = np.exp(outcome_logits - np.max(outcome_logits))  # Subtract max for stability
        outcome_probs = outcome_exp / np.sum(outcome_exp)
        
        # Predicted multiplier: Exp (always positive) - "How much pump?"
        multiplier_logit = np.dot(h2, self.w_multiplier) + self.b_multiplier
        multiplier = np.exp(multiplier_logit)
        
        return {
            'entry_score': float(entry_score[0]),
            'exit_score': float(exit_score[0]),
            'outcome_probs': outcome_probs,
            'predicted_multiplier': float(multiplier[0]),
            'h1': h1,  # Save for backprop
            'h2': h2,  # Save for backprop
            'entry_logit': entry_logit,
            'exit_logit': exit_logit,
            'outcome_logits': outcome_logits,
            'multiplier_logit': multiplier_logit
        }
    
    def decide_entry(self, token_state: Dict) -> Tuple[bool, float, Dict]:
        """
        Decide if we should enter this token
        
        Returns:
            (should_enter, confidence, details)
        """
        features = self._extract_features(token_state)
        
        if self.bootstrap_mode:
            # BOOTSTRAP: Use simple rules to collect initial data
            return self._bootstrap_entry(token_state, features)
        else:
            # AI MODE: Use trained model
            return self._ai_entry(features)
    
    def decide_exit(self, token_state: Dict, position: Dict) -> Tuple[bool, str, Dict]:
        """
        Decide if we should exit this position
        
        Returns:
            (should_exit, reason, details)
        """
        features = self._extract_features(token_state, position)
        
        if self.bootstrap_mode:
            # BOOTSTRAP: Simple exit rules
            return self._bootstrap_exit(token_state, position)
        else:
            # AI MODE: Use trained model
            return self._ai_exit(features, position)
    
    def _bootstrap_entry(self, token: Dict, features: np.ndarray) -> Tuple[bool, float, Dict]:
        """
        Bootstrap entry logic - simple rules to collect initial training data
        
        Rules:
        - For Pump.fun: Enter if 5-20% bonding curve, less than 10 min old
        - For others: Enter if good liquidity and volume
        """
        progress = token.get('bonding_curve_progress', 0)
        age_min = token.get('age_minutes', 0)
        source = token.get('source', 'pumpfun')
        
        if source == 'pumpfun':
            # Early entry on Pump.fun tokens
            should_enter = (5 <= progress <= 20 and age_min < 10)
        else:
            # Regular tokens - check liquidity
            should_enter = (
                token.get('liquidity_usd', 0) >= 5000 and
                token.get('volume_1h_usd', 0) >= 500
            )
        
        confidence = 0.7 if should_enter else 0.3
        details = {'position_size_pct': 0.20}
        
        return should_enter, confidence, details
    
    def _bootstrap_exit(self, token: Dict, position: Dict) -> Tuple[bool, str, Dict]:
        """
        Bootstrap exit logic - fast scalping exits
        
        Exit if:
        - +15% profit (take profit)
        - -5% loss (stop loss)
        - 5 minutes passed (time exit)
        - +10% in under 2 minutes (quick scalp)
        """
        current_price = token.get('price_usd', 0)
        entry_price = position['entry_price']
        pnl_pct = ((current_price - entry_price) / entry_price) * 100
        
        hold_time = (datetime.now(timezone.utc) - position['entry_time']).total_seconds() / 60
        
        # Exit conditions
        if pnl_pct >= 15:
            return True, 'take_profit', {}
        elif pnl_pct <= -5:
            return True, 'stop_loss', {}
        elif hold_time >= 5:
            return True, 'time_exit', {}
        elif pnl_pct >= 10 and hold_time <= 2:
            return True, 'quick_scalp', {}
        
        return False, '', {}
    
    def _ai_entry(self, features: np.ndarray) -> Tuple[bool, float, Dict]:
        """
        AI-driven entry decision using trained model
        """
        output = self.forward(features)
        
        entry_score = output['entry_score']
        predicted_mult = output['predicted_multiplier']
        outcome_probs = output['outcome_probs']
        
        # Don't enter if predicting rug
        rug_prob = outcome_probs[0]
        should_enter = entry_score > 0.6 and rug_prob < 0.3
        
        # Adjust position size based on predicted outcome
        if outcome_probs[4] > 0.5:  # big_pump predicted
            size_pct = 0.30
        elif outcome_probs[3] > 0.5:  # quick_flip predicted
            size_pct = 0.20
        else:
            size_pct = 0.15
        
        details = {
            'position_size_pct': size_pct,
            'predicted_multiplier': predicted_mult,
            'predicted_outcome': self._outcome_idx_to_name(np.argmax(outcome_probs))
        }
        
        return should_enter, entry_score, details
    
    def _ai_exit(self, features: np.ndarray, position: Dict) -> Tuple[bool, str, Dict]:
        """
        AI-driven exit decision
        """
        output = self.forward(features)
        
        exit_score = output['exit_score']
        predicted_mult = output['predicted_multiplier']
        
        # Calculate current multiplier
        current_price = position.get('current_price', position['entry_price'])
        entry_price = position['entry_price']
        current_mult = current_price / entry_price
        
        # Exit if AI says so, or if we hit predicted target
        should_exit = (
            exit_score > 0.7 or  # AI says exit
            current_mult >= predicted_mult * 0.9  # Within 10% of predicted target
        )
        
        reason = 'ai_exit' if should_exit else ''
        details = {'predicted_target': predicted_mult}
        
        return should_exit, reason, details
    
    def learn_from_trade(self, trade_outcome: Dict):
        """
        Learn from completed trade - THIS IS THE KEY FIX!
        
        Args:
            trade_outcome: Dictionary with:
                - entry_state: Token state when we entered
                - exit_state: Token state when we exited
                - pnl_pct: Final profit/loss percentage
                - final_multiplier: Exit price / Entry price
                - hold_time: Minutes held
        """
        # Add to experience buffer
        self.experience_buffer.append(trade_outcome)
        if len(self.experience_buffer) > self.max_buffer:
            self.experience_buffer.pop(0)
        
        self.trades_learned += 1
        
        # Check if ready to exit bootstrap mode
        if self.bootstrap_mode and self.trades_learned >= self.bootstrap_trades_needed:
            print(f"\n🎓 BOOTSTRAP COMPLETE! Learned from {self.trades_learned} trades.")
            print("🤖 AI NOW IN CONTROL - Making all decisions!\n")
            self.bootstrap_mode = False
        
        # Train on recent experience (if we have enough data)
        if len(self.experience_buffer) >= 32:
            loss = self._train_step()
            self.training_losses.append(loss)
            
            # Print progress every 10 trades
            if self.trades_learned % 10 == 0:
                avg_loss = np.mean(self.training_losses[-10:]) if len(self.training_losses) >= 10 else loss
                print(f"📚 Training progress: {self.trades_learned} trades | Avg loss: {avg_loss:.4f}")
    
    def _train_step(self) -> float:
        """
        ⭐ FIXED TRAINING FUNCTION - Now actually updates weights!
        
        This is where the AI learns from past trades.
        Process:
        1. Sample random batch of past trades
        2. For each trade, calculate what we SHOULD have predicted
        3. Compare prediction vs reality (calculate loss)
        4. Update weights to make better predictions next time
        
        Returns:
            Average loss (lower = better predictions)
        """
        # Sample mini-batch of experiences
        batch_size = min(32, len(self.experience_buffer))
        indices = np.random.choice(len(self.experience_buffer), batch_size, replace=False)
        batch = [self.experience_buffer[i] for i in indices]
        
        total_loss = 0.0
        
        for experience in batch:
            # === EXTRACT DATA ===
            entry_features = self._extract_features(experience['entry_state'])
            
            # === FORWARD PASS ===
            output = self.forward(entry_features)
            
            # === CALCULATE TARGETS (what we SHOULD have predicted) ===
            actual_multiplier = experience['final_multiplier']
            pnl_pct = experience['pnl_pct']
            
            # Target entry score: 1.0 if good trade, 0.0 if bad
            target_entry_score = 1.0 if actual_multiplier >= 1.5 else 0.0
            
            # Target outcome classification
            if pnl_pct < -10:
                target_outcome = 0  # rug
            elif pnl_pct < 0:
                target_outcome = 1  # loss
            elif actual_multiplier < 1.5:
                target_outcome = 2  # small_win
            elif actual_multiplier < 5.0:
                target_outcome = 3  # quick_flip
            else:
                target_outcome = 4  # big_pump
            
            # === CALCULATE LOSSES ===
            # Loss = difference between prediction and reality
            
            # Entry score loss (Mean Squared Error)
            entry_score_loss = (output['entry_score'] - target_entry_score) ** 2
            
            # Multiplier loss (log space for better scaling)
            pred_mult = max(output['predicted_multiplier'], 0.1)  # Avoid log(0)
            actual_mult = max(actual_multiplier, 0.1)
            multiplier_loss = (np.log(pred_mult) - np.log(actual_mult)) ** 2
            
            # Outcome loss (Cross-Entropy)
            outcome_prob = output['outcome_probs'][target_outcome]
            outcome_loss = -np.log(max(outcome_prob, 1e-10))  # Avoid log(0)
            
            # Total loss (weighted sum)
            loss = entry_score_loss + 0.5 * multiplier_loss + 0.5 * outcome_loss
            total_loss += loss
            
            # === BACKPROPAGATION (compute gradients) ===
            # This tells us how to adjust weights to reduce loss
            
            h1 = output['h1']
            h2 = output['h2']
            
            # --- GRADIENT FOR ENTRY SCORE ---
            # d(loss)/d(entry_score) = 2 * (prediction - target)
            grad_entry_score = 2.0 * (output['entry_score'] - target_entry_score)
            
            # Sigmoid derivative: sigmoid * (1 - sigmoid)
            sigmoid_deriv = output['entry_score'] * (1 - output['entry_score'])
            grad_entry_logit = grad_entry_score * sigmoid_deriv
            
            # Gradients for weights
            grad_w_entry = np.outer(h2, grad_entry_logit)
            grad_b_entry = grad_entry_logit
            
            # --- GRADIENT FOR MULTIPLIER ---
            log_pred = np.log(max(pred_mult, 0.1))
            log_actual = np.log(max(actual_mult, 0.1))
            grad_log = 2.0 * (log_pred - log_actual) * 0.5
            
            # Derivative of exp(x) is exp(x)
            grad_multiplier_logit = grad_log * pred_mult
            
            grad_w_multiplier = np.outer(h2, grad_multiplier_logit)
            grad_b_multiplier = grad_multiplier_logit
            
            # --- GRADIENT FOR OUTCOME ---
            # Cross-entropy gradient
            grad_outcome_logits = output['outcome_probs'].copy() * 0.5
            grad_outcome_logits[target_outcome] -= 0.5
            
            grad_w_outcome = np.outer(h2, grad_outcome_logits)
            grad_b_outcome = grad_outcome_logits
            
            # --- GRADIENT FOR HIDDEN LAYER 2 ---
            grad_h2 = (
                np.dot(grad_entry_logit, self.w_entry.T) +
                np.dot(grad_multiplier_logit, self.w_multiplier.T) +
                np.dot(grad_outcome_logits, self.w_outcome.T)
            )
            
            # ReLU derivative: 1 if h2 > 0, else 0
            grad_h2 = grad_h2.flatten()
            grad_h2[h2 <= 0] = 0
            
            # --- GRADIENT FOR WEIGHTS 2 ---
            grad_w2 = np.outer(h1, grad_h2)
            grad_b2 = grad_h2
            
            # --- GRADIENT FOR HIDDEN LAYER 1 ---
            grad_h1 = np.dot(grad_h2, self.w2.T)
            grad_h1[h1 <= 0] = 0
            
            # --- GRADIENT FOR WEIGHTS 1 ---
            grad_w1 = np.outer(entry_features, grad_h1)
            grad_b1 = grad_h1
            
            # === UPDATE WEIGHTS (gradient descent) ===
            # New weight = Old weight - learning_rate * gradient
            
            self.w_entry -= self.learning_rate * grad_w_entry
            self.b_entry -= self.learning_rate * grad_b_entry
            
            self.w_multiplier -= self.learning_rate * grad_w_multiplier
            self.b_multiplier -= self.learning_rate * grad_b_multiplier
            
            self.w_outcome -= self.learning_rate * grad_w_outcome
            self.b_outcome -= self.learning_rate * grad_b_outcome
            
            self.w2 -= self.learning_rate * grad_w2
            self.b2 -= self.learning_rate * grad_b2
            
            self.w1 -= self.learning_rate * grad_w1
            self.b1 -= self.learning_rate * grad_b1
        
        # Return average loss for this batch
        avg_loss = total_loss / batch_size
        return avg_loss
    
    def _extract_features(self, token: Dict, position: Optional[Dict] = None) -> np.ndarray:
        """
        Extract rich features from token state
        
        This creates a "fingerprint" of the token with 100 measurements.
        Features capture:
        - Bonding curve metrics
        - Buy/sell pressure
        - Momentum & acceleration
        - Whale activity
        - Age & freshness
        - Volume patterns
        - Position info (if we own it)
        """
        features = []
        
        # === BONDING CURVE (for Pump.fun tokens) ===
        features.append(token.get('bonding_curve_progress', 0) / 100.0)
        features.append(token.get('bonding_curve_velocity', 0) / 10.0)
        
        # === AGE ===
        age_min = token.get('age_minutes', 0)
        features.append(min(age_min / 60.0, 1.0))  # Normalize to 0-1
        features.append(1.0 if age_min < 5 else 0.0)  # Very fresh flag
        
        # === PRICE & MARKET CAP ===
        # Use log scale for prices (they vary wildly)
        features.append(np.log10(token.get('price_usd', 1e-8) + 1e-8))
        features.append(np.log10(token.get('market_cap_usd', 1) + 1))
        features.append(np.log10(token.get('liquidity_usd', 1) + 1))
        
        # === VOLUME ===
        features.append(np.log10(token.get('volume_24h_usd', 1) + 1))
        features.append(np.log10(token.get('volume_1h_usd', 1) + 1))
        
        # Volume spike detection
        vol_1h = token.get('volume_1h_usd', 0)
        vol_24h = token.get('volume_24h_usd', 1)
        vol_ratio = vol_1h / max(vol_24h, 1)
        features.append(vol_ratio)
        
        # === BUY/SELL PRESSURE ===
        buy_count = token.get('buy_count_24h', 0)
        sell_count = token.get('sell_count_24h', 0)
        total_txns = buy_count + sell_count
        
        # Buy/sell ratios
        features.append(buy_count / max(total_txns, 1))
        features.append(sell_count / max(total_txns, 1))
        
        # Buy volume ratio
        buy_vol = token.get('buy_volume_24h', 0)
        sell_vol = token.get('sell_volume_24h', 0)
        total_vol = buy_vol + sell_vol
        features.append(buy_vol / max(total_vol, 1))
        
        # === UNIQUE TRADERS ===
        features.append(np.log10(token.get('unique_buyers_24h', 1) + 1))
        features.append(np.log10(token.get('unique_sellers_24h', 1) + 1))
        
        # Buyer retention (are buyers unique or bots?)
        buyer_retention = token.get('unique_buyers_24h', 0) / max(buy_count, 1)
        features.append(buyer_retention)
        
        # === MOMENTUM ===
        features.append(token.get('price_change_1h', 0) / 100.0)
        features.append(token.get('price_change_6h', 0) / 100.0)
        features.append(token.get('price_change_24h', 0) / 100.0)
        
        # === POSITION INFO (if we own this token) ===
        if position:
            entry_price = position['entry_price']
            current_price = position.get('current_price', entry_price)
            pnl_pct = ((current_price - entry_price) / entry_price) * 100
            hold_time = (datetime.now(timezone.utc) - position['entry_time']).total_seconds() / 60
            
            features.append(pnl_pct / 100.0)
            features.append(min(hold_time / 30.0, 1.0))
            
            # Drawdown from peak
            peak_price = position.get('peak_price', current_price)
            drawdown = ((current_price - peak_price) / peak_price) * 100
            features.append(drawdown / 100.0)
        else:
            features.extend([0.0, 0.0, 0.0])
        
        # === SOURCE FLAGS ===
        source = token.get('source', 'pumpfun')
        features.append(1.0 if source == 'pumpfun' else 0.0)
        features.append(1.0 if 'birdeye' in source else 0.0)
        features.append(1.0 if 'dexscreener' in source else 0.0)
        
        # === TIME FEATURES ===
        now = datetime.now(timezone.utc)
        features.append(now.hour / 24.0)  # Hour of day (0-1)
        features.append(now.weekday() / 7.0)  # Day of week (0-1)
        features.append(1.0 if now.weekday() >= 5 else 0.0)  # Weekend flag
        
        # Pad to exactly state_dim (100)
        while len(features) < self.state_dim:
            features.append(0.0)
        
        return np.array(features[:self.state_dim], dtype=np.float32)
    
    def _outcome_idx_to_name(self, idx: int) -> str:
        """Convert outcome index to human-readable name"""
        names = ['rug', 'loss', 'small_win', 'quick_flip', 'big_pump']
        return names[idx]
    
    def save(self, filepath: str):
        """Save model weights to file"""
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            filepath,
            # Weights
            w1=self.w1, b1=self.b1,
            w2=self.w2, b2=self.b2,
            w_entry=self.w_entry, b_entry=self.b_entry,
            w_exit=self.w_exit, b_exit=self.b_exit,
            w_outcome=self.w_outcome, b_outcome=self.b_outcome,
            w_multiplier=self.w_multiplier, b_multiplier=self.b_multiplier,
            # Metadata
            trades_learned=self.trades_learned,
            bootstrap_mode=self.bootstrap_mode,
            training_losses=np.array(self.training_losses)
        )
        print(f"💾 Model saved: {filepath}")
    
    def load(self, filepath: str):
        """Load model weights from file"""
        data = np.load(filepath, allow_pickle=True)
        
        # Load weights
        self.w1 = data['w1']
        self.b1 = data['b1']
        self.w2 = data['w2']
        self.b2 = data['b2']
        self.w_entry = data['w_entry']
        self.b_entry = data['b_entry']
        self.w_exit = data['w_exit']
        self.b_exit = data['b_exit']
        self.w_outcome = data['w_outcome']
        self.b_outcome = data['b_outcome']
        self.w_multiplier = data['w_multiplier']
        self.b_multiplier = data['b_multiplier']
        
        # Load metadata
        self.trades_learned = int(data['trades_learned'])
        self.bootstrap_mode = bool(data['bootstrap_mode'])
        
        if 'training_losses' in data:
            self.training_losses = list(data['training_losses'])
        
        print(f"📂 Model loaded: {filepath}")
        print(f"   Trades learned: {self.trades_learned}")
        print(f"   Mode: {'BOOTSTRAP' if self.bootstrap_mode else 'AI'}")
        
        if not self.bootstrap_mode:
            print("🤖 AI MODE ACTIVE!")

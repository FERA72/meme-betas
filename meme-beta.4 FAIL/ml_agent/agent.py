# ml_agent/agent.py
"""
ML AGENT V2 - IMPROVED LEARNING

Changes from V1:
- Better bootstrap rules (smarter entry logic)
- Tracks missed opportunities (learns from rejections)
- More features extracted
- Better exit timing
"""

import numpy as np
from typing import Dict, Tuple, Optional, List
from pathlib import Path
import json
from datetime import datetime, timezone


class MLAgent:
    """
    Machine Learning Agent with improved training
    
    TWO MODES:
    1. BOOTSTRAP (first 100 trades): Improved rules, collects data
    2. AI MODE (after 100 trades): AI makes all decisions
    
    NEW: Tracks ALL decisions (entries AND rejections)
    """
    
    def __init__(self, state_dim=100, hidden_dim=256):
        self.state_dim = state_dim
        self.hidden_dim = hidden_dim
        
        # Neural network weights
        self.w1 = np.random.randn(state_dim, hidden_dim) * np.sqrt(2.0 / state_dim)
        self.b1 = np.zeros(hidden_dim)
        
        self.w2 = np.random.randn(hidden_dim, hidden_dim) * np.sqrt(2.0 / hidden_dim)
        self.b2 = np.zeros(hidden_dim)
        
        self.w_entry = np.random.randn(hidden_dim, 1) * np.sqrt(2.0 / hidden_dim)
        self.b_entry = np.zeros(1)
        
        self.w_exit = np.random.randn(hidden_dim, 1) * np.sqrt(2.0 / hidden_dim)
        self.b_exit = np.zeros(1)
        
        self.w_outcome = np.random.randn(hidden_dim, 5) * np.sqrt(2.0 / hidden_dim)
        self.b_outcome = np.zeros(5)
        
        self.w_multiplier = np.random.randn(hidden_dim, 1) * np.sqrt(2.0 / hidden_dim)
        self.b_multiplier = np.zeros(1)
        
        # Training settings
        self.learning_rate = 0.0001
        self.experience_buffer: List[Dict] = []
        self.max_buffer = 10000
        
        # NEW: Track missed opportunities
        self.missed_opportunities: List[Dict] = []
        self.max_missed = 5000
        
        # Stats
        self.trades_learned = 0
        self.rejections_tracked = 0
        self.bootstrap_mode = True
        self.bootstrap_trades_needed = 100
        
        self.training_losses = []
        
    def forward(self, state: np.ndarray) -> Dict[str, np.ndarray]:
        """Forward pass through neural network"""
        h1 = np.maximum(0, np.dot(state, self.w1) + self.b1)
        h2 = np.maximum(0, np.dot(h1, self.w2) + self.b2)
        
        entry_logit = np.dot(h2, self.w_entry) + self.b_entry
        entry_score = 1.0 / (1.0 + np.exp(-entry_logit))
        
        exit_logit = np.dot(h2, self.w_exit) + self.b_exit
        exit_score = 1.0 / (1.0 + np.exp(-exit_logit))
        
        outcome_logits = np.dot(h2, self.w_outcome) + self.b_outcome
        outcome_exp = np.exp(outcome_logits - np.max(outcome_logits))
        outcome_probs = outcome_exp / np.sum(outcome_exp)
        
        multiplier_logit = np.dot(h2, self.w_multiplier) + self.b_multiplier
        multiplier = np.exp(multiplier_logit)
        
        return {
            'entry_score': float(entry_score[0]),
            'exit_score': float(exit_score[0]),
            'outcome_probs': outcome_probs,
            'predicted_multiplier': float(multiplier[0]),
            'h1': h1,
            'h2': h2,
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
            return self._bootstrap_entry(token_state, features)
        else:
            return self._ai_entry(features)
    
    def decide_exit(self, token_state: Dict, position: Dict) -> Tuple[bool, str, Dict]:
        """
        Decide if we should exit this position
        
        Returns:
            (should_exit, reason, details)
        """
        features = self._extract_features(token_state, position)
        
        if self.bootstrap_mode:
            return self._bootstrap_exit(token_state, position)
        else:
            return self._ai_exit(features, position)
    
    def _bootstrap_entry(self, token: Dict, features: np.ndarray) -> Tuple[bool, float, Dict]:
        """
        IMPROVED bootstrap entry logic
        
        OLD rules were too strict:
        - PumpFun: 5-20% progress, <10min old
        - Others: $5k liquidity, $500 volume
        
        NEW rules are smarter:
        - Multiple criteria combinations
        - Momentum-based entry
        - Volume acceleration detection
        """
        source = token.get('source', 'unknown').lower()
        
        # === PUMPFUN TOKENS ===
        if source == 'pumpfun':
            progress = token.get('bonding_curve_progress', 0)
            age_min = token.get('age_minutes', 0)
            sol_raised = token.get('bonding_curve_sol', 0)
            
            # Multiple entry conditions (any can trigger)
            
            # Condition 1: Early entry (3-25% progress, fresh)
            early_entry = (3 <= progress <= 25 and age_min < 15)
            
            # Condition 2: Strong momentum (any progress, good funding, recent)
            momentum_entry = (sol_raised >= 5 and age_min < 30)
            
            # Condition 3: Near completion (85-95%, riding final push)
            late_entry = (85 <= progress <= 95 and age_min < 60)
            
            should_enter = early_entry or momentum_entry or late_entry
            
            confidence = 0.75 if should_enter else 0.25
            details = {'position_size_pct': 0.20}
            
            return should_enter, confidence, details
        
        # === REGULAR TOKENS ===
        liquidity = token.get('liquidity_usd', 0)
        volume_24h = token.get('volume_24h_usd', 0)
        volume_1h = token.get('volume_1h_usd', 0)
        
        # Estimate 1h volume if missing
        if volume_1h == 0 and volume_24h > 0:
            volume_1h = volume_24h / 24
        
        buy_sell_ratio = token.get('buy_sell_ratio', 0)
        unique_buyers = token.get('unique_buyers_24h', 0)
        price_change_1h = token.get('price_change_1h', 0)
        volume_auth = token.get('volume_authenticity_score', 100)
        
        # Multiple entry conditions
        
        # Condition 1: Strong fundamentals
        strong_fundamentals = (
            liquidity >= 15000 and
            volume_24h >= 25000 and
            volume_1h >= 1500 and
            buy_sell_ratio >= 1.2 and
            volume_auth >= 60
        )
        
        # Condition 2: High momentum (relaxed liquidity if momentum strong)
        high_momentum = (
            liquidity >= 10000 and
            volume_1h >= 2000 and
            price_change_1h >= 10 and
            buy_sell_ratio >= 1.5 and
            volume_auth >= 70
        )
        
        # Condition 3: Organic growth (good trader diversity)
        organic_growth = (
            liquidity >= 12000 and
            unique_buyers >= 50 and
            buy_sell_ratio >= 1.3 and
            volume_1h >= 1000 and
            volume_auth >= 65
        )
        
        should_enter = strong_fundamentals or high_momentum or organic_growth
        
        confidence = 0.70 if should_enter else 0.30
        details = {'position_size_pct': 0.20}
        
        return should_enter, confidence, details
    
    def _bootstrap_exit(self, token: Dict, position: Dict) -> Tuple[bool, str, Dict]:
        """
        IMPROVED exit logic - hold winners longer
        
        OLD: +15% profit, -5% loss, 5min timeout
        NEW: +40% profit, -8% loss, 20min timeout with momentum check
        """
        current_price = token.get('price_usd', 0)
        entry_price = position['entry_price']
        pnl_pct = ((current_price - entry_price) / entry_price) * 100
        
        hold_time = (datetime.now(timezone.utc) - position['entry_time']).total_seconds() / 60
        
        # Peak tracking
        peak_price = position.get('peak_price', entry_price)
        drawdown_from_peak = ((current_price - peak_price) / peak_price) * 100
        
        # Exit conditions (improved)
        
        # 1. Take profit at +40% (was +15%)
        if pnl_pct >= 40:
            return True, 'take_profit', {}
        
        # 2. Stop loss at -8% (was -5%)
        if pnl_pct <= -8:
            return True, 'stop_loss', {}
        
        # 3. Trail stop: -15% from peak (only if we're in profit)
        if pnl_pct > 5 and drawdown_from_peak <= -15:
            return True, 'trailing_stop', {}
        
        # 4. Time exit with momentum check (20min, was 5min)
        if hold_time >= 20:
            # Check if momentum is dying
            buy_sell = token.get('buy_sell_ratio', 1)
            
            # Exit if losing momentum AND not profitable enough
            if buy_sell < 1.0 and pnl_pct < 10:
                return True, 'time_exit_momentum_dead', {}
            
            # Exit if held too long regardless
            if hold_time >= 30:
                return True, 'time_exit_max', {}
        
        # 5. Quick scalp: +25% in under 5 minutes
        if pnl_pct >= 25 and hold_time <= 5:
            return True, 'quick_scalp', {}
        
        return False, '', {}
    
    def _ai_entry(self, features: np.ndarray) -> Tuple[bool, float, Dict]:
        """AI-driven entry decision using trained model"""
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
        """AI-driven exit decision"""
        output = self.forward(features)
        
        exit_score = output['exit_score']
        predicted_mult = output['predicted_multiplier']
        
        # Calculate current multiplier
        current_price = position.get('current_price', position['entry_price'])
        entry_price = position['entry_price']
        current_mult = current_price / entry_price
        
        # Exit if AI says so, or if we hit predicted target
        should_exit = (
            exit_score > 0.7 or
            current_mult >= predicted_mult * 0.9
        )
        
        reason = 'ai_exit' if should_exit else ''
        details = {'predicted_target': predicted_mult}
        
        return should_exit, reason, details
    
    def track_rejection(self, token_state: Dict, features: np.ndarray):
        """
        NEW: Track tokens we rejected
        
        Later we'll check what happened to them
        Learn: "Should I have entered?"
        """
        rejection = {
            'token': token_state.copy(),
            'features': features.copy(),
            'rejected_at': datetime.now(timezone.utc),
            'outcome': None  # Will be filled later
        }
        
        self.missed_opportunities.append(rejection)
        
        # Limit buffer size
        if len(self.missed_opportunities) > self.max_missed:
            self.missed_opportunities.pop(0)
        
        self.rejections_tracked += 1
    
    def learn_from_trade(self, trade_outcome: Dict):
        """
        Learn from completed trade
        """
        # Add to experience buffer
        self.experience_buffer.append(trade_outcome)
        if len(self.experience_buffer) > self.max_buffer:
            self.experience_buffer.pop(0)
        
        self.trades_learned += 1
        
        # Check if ready to exit bootstrap mode
        if self.bootstrap_mode and self.trades_learned >= self.bootstrap_trades_needed:
            print(f"\n🎓 BOOTSTRAP COMPLETE! Learned from {self.trades_learned} trades.")
            print(f"📊 Also tracked {self.rejections_tracked} rejections.")
            print("🤖 AI NOW IN CONTROL - Making all decisions!\n")
            self.bootstrap_mode = False
        
        # Train on recent experience
        if len(self.experience_buffer) >= 32:
            loss = self._train_step()
            self.training_losses.append(loss)
            
            if self.trades_learned % 10 == 0:
                avg_loss = np.mean(self.training_losses[-10:]) if len(self.training_losses) >= 10 else loss
                print(f"📚 Training progress: {self.trades_learned} trades | Avg loss: {avg_loss:.4f}")
    
    def _train_step(self) -> float:
        """Training function - updates weights based on outcomes"""
        batch_size = min(32, len(self.experience_buffer))
        indices = np.random.choice(len(self.experience_buffer), batch_size, replace=False)
        batch = [self.experience_buffer[i] for i in indices]
        
        total_loss = 0.0
        
        for experience in batch:
            entry_features = self._extract_features(experience['entry_state'])
            output = self.forward(entry_features)
            
            actual_multiplier = experience['final_multiplier']
            pnl_pct = experience['pnl_pct']
            
            # Target entry score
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
            
            # Calculate losses
            entry_score_loss = (output['entry_score'] - target_entry_score) ** 2
            
            pred_mult = max(output['predicted_multiplier'], 0.1)
            actual_mult = max(actual_multiplier, 0.1)
            multiplier_loss = (np.log(pred_mult) - np.log(actual_mult)) ** 2
            
            outcome_prob = output['outcome_probs'][target_outcome]
            outcome_loss = -np.log(max(outcome_prob, 1e-10))
            
            loss = entry_score_loss + 0.5 * multiplier_loss + 0.5 * outcome_loss
            total_loss += loss
            
            # Backpropagation
            h1 = output['h1']
            h2 = output['h2']
            
            # Entry score gradients
            grad_entry_score = 2.0 * (output['entry_score'] - target_entry_score)
            sigmoid_deriv = output['entry_score'] * (1 - output['entry_score'])
            grad_entry_logit = grad_entry_score * sigmoid_deriv
            
            grad_w_entry = np.outer(h2, grad_entry_logit)
            grad_b_entry = grad_entry_logit
            
            # Multiplier gradients
            log_pred = np.log(max(pred_mult, 0.1))
            log_actual = np.log(max(actual_mult, 0.1))
            grad_log = 2.0 * (log_pred - log_actual) * 0.5
            grad_multiplier_logit = grad_log * pred_mult
            
            grad_w_multiplier = np.outer(h2, grad_multiplier_logit)
            grad_b_multiplier = grad_multiplier_logit
            
            # Outcome gradients
            grad_outcome_logits = output['outcome_probs'].copy() * 0.5
            grad_outcome_logits[target_outcome] -= 0.5
            
            grad_w_outcome = np.outer(h2, grad_outcome_logits)
            grad_b_outcome = grad_outcome_logits
            
            # Hidden layer 2 gradients
            grad_h2 = (
                np.dot(grad_entry_logit, self.w_entry.T) +
                np.dot(grad_multiplier_logit, self.w_multiplier.T) +
                np.dot(grad_outcome_logits, self.w_outcome.T)
            )
            
            grad_h2 = grad_h2.flatten()
            grad_h2[h2 <= 0] = 0
            
            # Weights 2 gradients
            grad_w2 = np.outer(h1, grad_h2)
            grad_b2 = grad_h2
            
            # Hidden layer 1 gradients
            grad_h1 = np.dot(grad_h2, self.w2.T)
            grad_h1[h1 <= 0] = 0
            
            # Weights 1 gradients
            grad_w1 = np.outer(entry_features, grad_h1)
            grad_b1 = grad_h1
            
            # Update weights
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
        
        avg_loss = total_loss / batch_size
        return avg_loss
    
    def _extract_features(self, token: Dict, position: Optional[Dict] = None) -> np.ndarray:
        """
        Extract features with IMPROVED metrics
        
        NEW features added:
        - Volume authenticity score
        - Unique buyer count
        - More detailed momentum indicators
        """
        features = []
        
        # Bonding curve
        features.append(token.get('bonding_curve_progress', 0) / 100.0)
        features.append(token.get('bonding_curve_velocity', 0) / 10.0)
        features.append(token.get('bonding_curve_sol', 0) / 100.0)  # SOL raised
        
        # Age
        age_min = token.get('age_minutes', 0)
        features.append(min(age_min / 60.0, 1.0))
        features.append(1.0 if age_min < 5 else 0.0)
        features.append(1.0 if age_min < 15 else 0.0)
        
        # Price & Market Cap
        features.append(np.log10(token.get('price_usd', 1e-8) + 1e-8))
        features.append(np.log10(token.get('market_cap_usd', 1) + 1))
        features.append(np.log10(token.get('liquidity_usd', 1) + 1))
        
        # Volume
        features.append(np.log10(token.get('volume_24h_usd', 1) + 1))
        features.append(np.log10(token.get('volume_1h_usd', 1) + 1))
        
        vol_1h = token.get('volume_1h_usd', 0)
        vol_24h = token.get('volume_24h_usd', 1)
        vol_ratio = vol_1h / max(vol_24h, 1)
        features.append(vol_ratio)
        
        # NEW: Volume authenticity
        features.append(token.get('volume_authenticity_score', 100) / 100.0)
        
        # Buy/Sell Pressure
        buy_count = token.get('buy_count_24h', 0)
        sell_count = token.get('sell_count_24h', 0)
        total_txns = buy_count + sell_count
        
        features.append(buy_count / max(total_txns, 1))
        features.append(sell_count / max(total_txns, 1))
        
        buy_vol = token.get('buy_volume_24h', 0)
        sell_vol = token.get('sell_volume_24h', 0)
        total_vol = buy_vol + sell_vol
        features.append(buy_vol / max(total_vol, 1))
        
        # Buy/sell ratio
        features.append(min(token.get('buy_sell_ratio', 0) / 3.0, 1.0))
        
        # NEW: Unique Traders
        features.append(np.log10(token.get('unique_buyers_24h', 1) + 1))
        features.append(np.log10(token.get('unique_sellers_24h', 1) + 1))
        
        buyer_retention = token.get('unique_buyers_24h', 0) / max(buy_count, 1)
        features.append(buyer_retention)
        
        # Momentum
        features.append(token.get('price_change_1h', 0) / 100.0)
        features.append(token.get('price_change_6h', 0) / 100.0)
        features.append(token.get('price_change_24h', 0) / 100.0)
        
        # NEW: Trades per minute
        features.append(min(token.get('trades_per_minute', 0) / 12.0, 1.0))
        
        # Position info (if we own this token)
        if position:
            entry_price = position['entry_price']
            current_price = position.get('current_price', entry_price)
            pnl_pct = ((current_price - entry_price) / entry_price) * 100
            hold_time = (datetime.now(timezone.utc) - position['entry_time']).total_seconds() / 60
            
            features.append(pnl_pct / 100.0)
            features.append(min(hold_time / 30.0, 1.0))
            
            peak_price = position.get('peak_price', current_price)
            drawdown = ((current_price - peak_price) / peak_price) * 100
            features.append(drawdown / 100.0)
        else:
            features.extend([0.0, 0.0, 0.0])
        
        # Source flags
        source = token.get('source', 'unknown').lower()
        features.append(1.0 if 'pumpfun' in source else 0.0)
        features.append(1.0 if 'birdeye' in source else 0.0)
        features.append(1.0 if 'dexscreener' in source else 0.0)
        
        # Time features
        now = datetime.now(timezone.utc)
        features.append(now.hour / 24.0)
        features.append(now.weekday() / 7.0)
        features.append(1.0 if now.weekday() >= 5 else 0.0)
        
        # Pad to state_dim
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
            w1=self.w1, b1=self.b1,
            w2=self.w2, b2=self.b2,
            w_entry=self.w_entry, b_entry=self.b_entry,
            w_exit=self.w_exit, b_exit=self.b_exit,
            w_outcome=self.w_outcome, b_outcome=self.b_outcome,
            w_multiplier=self.w_multiplier, b_multiplier=self.b_multiplier,
            trades_learned=self.trades_learned,
            rejections_tracked=self.rejections_tracked,
            bootstrap_mode=self.bootstrap_mode,
            training_losses=np.array(self.training_losses)
        )
        print(f"💾 Model saved: {filepath}")
    
    def load(self, filepath: str):
        """Load model weights from file"""
        data = np.load(filepath, allow_pickle=True)
        
        available = set(data.files)
        
        def _get_or_default(name: str, current):
            if name in available:
                return data[name]
            print(f"[MLAgent] Missing weight '{name}' in {filepath}, keeping current value.")
            return current
        
        self.w1 = _get_or_default('w1', self.w1)
        self.b1 = _get_or_default('b1', self.b1)
        self.w2 = _get_or_default('w2', self.w2)
        self.b2 = _get_or_default('b2', self.b2)
        self.w_entry = _get_or_default('w_entry', self.w_entry)
        self.b_entry = _get_or_default('b_entry', self.b_entry)
        self.w_exit = _get_or_default('w_exit', self.w_exit)
        self.b_exit = _get_or_default('b_exit', self.b_exit)
        self.w_outcome = _get_or_default('w_outcome', self.w_outcome)
        self.b_outcome = _get_or_default('b_outcome', self.b_outcome)
        self.w_multiplier = _get_or_default('w_multiplier', self.w_multiplier)
        self.b_multiplier = _get_or_default('b_multiplier', self.b_multiplier)
        
        if 'trades_learned' in available:
            self.trades_learned = int(data['trades_learned'])
        if 'rejections_tracked' in available:
            self.rejections_tracked = int(data['rejections_tracked'])
        if 'bootstrap_mode' in available:
            self.bootstrap_mode = bool(data['bootstrap_mode'])
        if 'training_losses' in available:
            self.training_losses = list(data['training_losses'])
        
        print(f"📂 Model loaded: {filepath}")
        print(f"   Trades learned: {self.trades_learned}")
        print(f"   Rejections tracked: {self.rejections_tracked}")
        print(f"   Mode: {'BOOTSTRAP' if self.bootstrap_mode else 'AI'}")
        
        if not self.bootstrap_mode:
            print("🤖 AI MODE ACTIVE!")

"""
DECISION LOGGER - Explainability Module

This module logs every decision with explanations.
For each trade, it records:
- What action was taken (BUY/SELL/HOLD)
- Why (top contributing features)
- Confidence level
- Current market state
- Alternative actions considered

This is CRITICAL for understanding and improving the model!
"""

import json
from datetime import datetime
from typing import Dict, List, Any, Optional
from pathlib import Path


class DecisionLogger:
    """
    Logs trading decisions with explanations.
    
    Each decision includes:
    - Timestamp
    - Coin mint
    - Action taken
    - Confidence score
    - Top 5 contributing features
    - Market state
    - Reasoning
    """
    
    def __init__(self, log_file: str = None):
        """
        Initialize decision logger.
        
        Args:
            log_file: Path to log file (default: ./logs/decisions.jsonl)
        """
        if log_file is None:
            log_file = "./logs/decisions.jsonl"
        
        self.log_file = Path(log_file)
        
        # Create logs directory if it doesn't exist
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        
        print(f"📝 Decision logger initialized: {self.log_file}")
    
    def log_decision(
        self,
        mint: str,
        action: str,
        confidence: float,
        features: Dict[str, Any],
        feature_importance: Dict[str, float] = None,
        price: float = None,
        position_size: float = None,
        reason: str = None,
        alternatives: Dict[str, float] = None,
        metadata: Dict[str, Any] = None
    ):
        """
        Log a trading decision.
        
        Args:
            mint: Coin mint address
            action: Action taken (BUY, SELL, HOLD)
            confidence: Model confidence (0-1)
            features: Dictionary of all features at decision time
            feature_importance: Feature importance scores from model
            price: Current price
            position_size: Size of position (USD)
            reason: Human-readable reason
            alternatives: Alternative actions considered {action: confidence}
            metadata: Additional metadata
        """
        # Build decision record
        decision = {
            'timestamp': datetime.now().isoformat(),
            'mint': mint,
            'action': action,
            'confidence': float(confidence),
            'price': float(price) if price else None,
            'position_size': float(position_size) if position_size else None
        }
        
        # Add top contributing features
        if feature_importance and features:
            # Sort features by importance
            sorted_features = sorted(
                feature_importance.items(),
                key=lambda x: x[1],
                reverse=True
            )
            
            # Get top 5
            top_features = []
            for feat_name, importance in sorted_features[:5]:
                if feat_name in features:
                    top_features.append({
                        'name': feat_name,
                        'value': features[feat_name],
                        'importance': float(importance)
                    })
            
            decision['top_features'] = top_features
        
        # Add reasoning
        if reason:
            decision['reason'] = reason
        else:
            # Generate automatic reasoning from top features
            if feature_importance and features:
                reasons = []
                for feat in decision.get('top_features', [])[:3]:
                    reasons.append(f"{feat['name']}={feat['value']:.4f}")
                decision['reason'] = f"Based on: {', '.join(reasons)}"
        
        # Add alternatives
        if alternatives:
            decision['alternatives'] = {k: float(v) for k, v in alternatives.items()}
        
        # Add metadata
        if metadata:
            decision['metadata'] = metadata
        
        # Write to log file (JSONL format - one JSON per line)
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(decision) + '\n')
    
    def log_buy(self, mint: str, confidence: float, **kwargs):
        """Log a BUY decision."""
        self.log_decision(mint, 'BUY', confidence, **kwargs)
    
    def log_sell(self, mint: str, confidence: float, **kwargs):
        """Log a SELL decision."""
        self.log_decision(mint, 'SELL', confidence, **kwargs)
    
    def log_hold(self, mint: str, confidence: float, **kwargs):
        """Log a HOLD decision."""
        self.log_decision(mint, 'HOLD', confidence, **kwargs)
    
    def log_exit(
        self,
        mint: str,
        reason: str,
        pnl: float = None,
        pnl_pct: float = None,
        entry_price: float = None,
        exit_price: float = None,
        hold_time: int = None
    ):
        """
        Log a position exit.
        
        Args:
            mint: Coin mint
            reason: Why we exited (stop_loss, take_profit, rug, etc.)
            pnl: Profit/loss in USD
            pnl_pct: Profit/loss percentage
            entry_price: Entry price
            exit_price: Exit price
            hold_time: Time held in minutes
        """
        exit_log = {
            'timestamp': datetime.now().isoformat(),
            'type': 'EXIT',
            'mint': mint,
            'reason': reason,
            'pnl': float(pnl) if pnl else None,
            'pnl_pct': float(pnl_pct) if pnl_pct else None,
            'entry_price': float(entry_price) if entry_price else None,
            'exit_price': float(exit_price) if exit_price else None,
            'hold_time_minutes': int(hold_time) if hold_time else None
        }
        
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(exit_log) + '\n')
    
    def log_error(self, error_type: str, message: str, details: Dict = None):
        """
        Log an error or warning.
        
        Args:
            error_type: Type of error (DATA_ERROR, MODEL_ERROR, TRADE_ERROR, etc.)
            message: Error message
            details: Additional error details
        """
        error_log = {
            'timestamp': datetime.now().isoformat(),
            'type': 'ERROR',
            'error_type': error_type,
            'message': message,
            'details': details or {}
        }
        
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(error_log) + '\n')
    
    def get_recent_decisions(self, n: int = 100) -> List[Dict]:
        """
        Get recent decisions from log.
        
        Args:
            n: Number of recent decisions to get
            
        Returns:
            List of decision dictionaries
        """
        if not self.log_file.exists():
            return []
        
        decisions = []
        
        with open(self.log_file, 'r') as f:
            for line in f:
                try:
                    decision = json.loads(line.strip())
                    decisions.append(decision)
                except json.JSONDecodeError:
                    continue
        
        # Return last n decisions
        return decisions[-n:]
    
    def print_decision(self, decision: Dict):
        """
        Pretty-print a decision.
        
        Args:
            decision: Decision dictionary
        """
        print(f"\n[{decision['timestamp']}] {decision.get('type', 'DECISION')}")
        print(f"Coin: {decision.get('mint', 'N/A')}")
        print(f"Action: {decision.get('action', 'N/A')}")
        print(f"Confidence: {decision.get('confidence', 0):.2f}")
        
        if 'price' in decision and decision['price']:
            print(f"Price: ${decision['price']:.6f}")
        
        if 'top_features' in decision:
            print("Top Features:")
            for feat in decision['top_features']:
                print(f"  - {feat['name']}: {feat['value']:.4f} (importance: {feat['importance']:.4f})")
        
        if 'reason' in decision:
            print(f"Reason: {decision['reason']}")
        
        if 'alternatives' in decision:
            print("Alternatives:")
            for action, conf in decision['alternatives'].items():
                print(f"  - {action}: {conf:.2f}")


# ============================================
# GLOBAL LOGGER INSTANCE
# ============================================

# Create a global logger that can be imported
logger = DecisionLogger()


# ============================================
# EXAMPLE USAGE
# ============================================

if __name__ == "__main__":
    """
    Test decision logger.
    
    To run: python explainability/logger.py
    """
    
    print("Testing Decision Logger...")
    print("=" * 60)
    
    # Create logger
    test_logger = DecisionLogger(log_file="./logs/test_decisions.jsonl")
    
    # Log a BUY decision
    print("\n1. Logging BUY decision...")
    test_logger.log_buy(
        mint="ABC123...",
        confidence=0.87,
        features={
            'vol_pulse_15m': 2.3,
            'buy_sell_ratio': 1.8,
            'liq_growing': 1.0,
            'momentum_15m': 0.15,
            'rsi_14': 65.0
        },
        feature_importance={
            'vol_pulse_15m': 0.35,
            'buy_sell_ratio': 0.28,
            'liq_growing': 0.15,
            'momentum_15m': 0.12,
            'rsi_14': 0.10
        },
        price=0.0001234,
        position_size=500.0,
        alternatives={
            'HOLD': 0.10,
            'SELL': 0.03
        }
    )
    
    # Log a SELL decision
    print("2. Logging SELL decision...")
    test_logger.log_sell(
        mint="ABC123...",
        confidence=0.92,
        features={
            'vol_pulse_15m': 0.5,
            'buy_sell_ratio': 0.6,
            'liq_draining': 1.0,
            'momentum_15m': -0.25
        },
        feature_importance={
            'liq_draining': 0.45,
            'momentum_15m': 0.30,
            'buy_sell_ratio': 0.15,
            'vol_pulse_15m': 0.10
        },
        price=0.0000890,
        reason="Liquidity draining rapidly - potential rug"
    )
    
    # Log an exit
    print("3. Logging position exit...")
    test_logger.log_exit(
        mint="ABC123...",
        reason="take_profit",
        pnl=125.50,
        pnl_pct=0.251,
        entry_price=0.0001234,
        exit_price=0.0001544,
        hold_time=23
    )
    
    # Log an error
    print("4. Logging error...")
    test_logger.log_error(
        error_type="DATA_ERROR",
        message="Failed to fetch latest candle data",
        details={'mint': 'XYZ789...', 'error': 'Connection timeout'}
    )
    
    # Read back recent decisions
    print("\n5. Reading recent decisions...")
    recent = test_logger.get_recent_decisions(n=10)
    
    print(f"\nFound {len(recent)} recent decisions:")
    for decision in recent:
        test_logger.print_decision(decision)
    
    print("\n✅ Decision logger test complete!")
    print(f"   Log file: {test_logger.log_file}")

"""
AI DECISION MAKER - FIXED TO BE MORE AGGRESSIVE

CHANGES:
1. ✅ Lowered confidence thresholds
2. ✅ Better fallback rules that actually trade
3. ✅ More lenient decision logic
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple, Optional
from pathlib import Path
import joblib
import os


class AIDecisionMaker:
    """
    AI-powered decision maker - NOW MORE AGGRESSIVE!
    
    Makes decisions based on learned experience, not hard-coded rules!
    """
    
    def __init__(self, model_path: Optional[str] = None):
        """Initialize AI decision maker"""
        self.model = None
        self.scaler = None
        self.feature_names = []
        self.model_id = None
        
        # Load model
        if model_path is None:
            model_path = self._find_latest_model()
        
        if model_path:
            self._load_model(model_path)
        else:
            print("⚠️  No trained model found! Using fallback rules.")
            print("   Train a model first: python cli.py train --days 7")
    
    def _find_latest_model(self) -> Optional[str]:
        """Find the most recently trained model"""
        models_dir = Path("./models")
        
        if not models_dir.exists():
            return None
        
        # Find all model directories
        model_dirs = [d for d in models_dir.iterdir() if d.is_dir() and d.name.startswith("imitation_")]
        
        if not model_dirs:
            return None
        
        # Sort by modification time (newest first)
        model_dirs.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        
        return str(model_dirs[0])
    
    def _load_model(self, model_path: str):
        """Load trained model from disk"""
        try:
            model_path = Path(model_path)
            
            # Load model files
            self.model = joblib.load(model_path / "model.pkl")
            self.scaler = joblib.load(model_path / "scaler.pkl")
            
            # Load metadata
            metadata = joblib.load(model_path / "metadata.pkl")
            self.model_id = metadata['model_id']
            self.feature_names = metadata['feature_names']
            
            print(f"✅ Loaded AI model: {self.model_id}")
            print(f"   Features: {len(self.feature_names)}")
            
        except Exception as e:
            print(f"❌ Failed to load model: {e}")
            self.model = None
    
    def has_model(self) -> bool:
        """Check if a trained model is loaded"""
        return self.model is not None
    
    def decide(self, token_features: Dict) -> Tuple[str, float, str]:
        """
        Make trading decision using AI model
        
        🔧 FIXED: More lenient decision logic
        
        Args:
            token_features: Dictionary of token features
            
        Returns:
            (action, confidence, reason) tuple
            - action: "BUY", "HOLD", or "SELL"
            - confidence: 0.0 to 1.0
            - reason: Human-readable explanation
        """
        if not self.has_model():
            # Fallback to simple rules if no model
            return self._fallback_decision(token_features)
        
        try:
            # Extract features in correct order
            feature_values = []
            for feat_name in self.feature_names:
                value = self._get_feature_value(token_features, feat_name)
                feature_values.append(value)
            
            # Create feature array
            X = np.array([feature_values])
            
            # Handle missing/invalid values
            X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
            
            # Scale features
            X_scaled = self.scaler.transform(X)
            
            # Get prediction
            action_idx = self.model.predict(X_scaled)[0]
            probabilities = self.model.predict_proba(X_scaled)[0]
            confidence = probabilities[action_idx]
            
            # Convert to action string
            action_map = {0: "BUY", 1: "HOLD", 2: "SELL"}
            action = action_map.get(action_idx, "HOLD")
            
            # 🔧 FIX: If model says SELL but with low confidence, convert to HOLD
            # This prevents the AI from being TOO bearish
            if action == "SELL" and confidence < 0.6:
                action = "HOLD"
                reason = f"AI unsure ({confidence:.0%}) - converted SELL to HOLD"
            else:
                # Generate reason based on decision
                reason = self._generate_reason(action, confidence, token_features)
            
            return action, float(confidence), reason
            
        except Exception as e:
            print(f"⚠️  AI decision error: {e}")
            return self._fallback_decision(token_features)
    
    def _get_feature_value(self, token_features: Dict, feat_name: str) -> float:
        """
        Get feature value from token dictionary
        Handles different naming conventions
        """
        # Direct match
        if feat_name in token_features:
            val = token_features[feat_name]
            return float(val) if val is not None else 0.0
        
        # Try common mappings
        mappings = {
            'liq_usd': 'liquidity',
            'liquidity_usd': 'liquidity',
            'price_usd': 'price',
            'vol_5m_usd': 'volume_5m',
            'vol_15m_usd': 'volume_15m',
            'vol_1h_usd': 'volume_1h',
        }
        
        for key, alt in mappings.items():
            if feat_name == key and alt in token_features:
                val = token_features[alt]
                return float(val) if val is not None else 0.0
            if feat_name == alt and key in token_features:
                val = token_features[key]
                return float(val) if val is not None else 0.0
        
        # Default to 0 if not found
        return 0.0
    
    def _generate_reason(self, action: str, confidence: float, features: Dict) -> str:
        """
        Generate human-readable reason for decision
        
        🔧 FIXED: Better explanations
        """
        score = features.get('score', 0)
        liquidity = features.get('liquidity', features.get('liq_usd', 0))
        
        conf_level = "HIGH" if confidence > 0.65 else "MEDIUM" if confidence > 0.45 else "LOW"
        
        if action == "BUY":
            return f"AI: {conf_level} confidence ({confidence:.0%}) - Pattern looks profitable"
        elif action == "SELL":
            return f"AI: {conf_level} confidence ({confidence:.0%}) - Pattern looks risky"
        else:  # HOLD
            return f"AI: {conf_level} confidence ({confidence:.0%}) - Uncertain pattern"
    
    def _fallback_decision(self, token_features: Dict) -> Tuple[str, float, str]:
        """
        Fallback decision logic when no model is available
        
        🔧 ULTRA AGGRESSIVE - Will definitely trade!
        """
        score = token_features.get('score', 0)
        liquidity = token_features.get('liquidity', token_features.get('liq_usd', 0))
        
        # 🔧 ULTRA AGGRESSIVE THRESHOLDS!
        
        # EXCEPTIONAL tokens: very high confidence
        if score >= 60:
            return "BUY", 0.9, "Fallback: EXCEPTIONAL score - must trade!"
        
        # GREAT tokens: high confidence
        elif score >= 50 and liquidity >= 1500:
            return "BUY", 0.85, "Fallback: Excellent score + strong liquidity"
        
        # VERY GOOD tokens: high confidence
        elif score >= 45 and liquidity >= 1200:
            return "BUY", 0.75, "Fallback: Great score + good liquidity"
        
        # GOOD tokens: medium-high confidence
        elif score >= 40 and liquidity >= 1000:
            return "BUY", 0.65, "Fallback: Very good score + decent liquidity"
        
        # DECENT tokens: medium confidence
        elif score >= 35 and liquidity >= 900:
            return "BUY", 0.55, "Fallback: Good score + adequate liquidity"
        
        # OK tokens: medium confidence
        elif score >= 30 and liquidity >= 800:
            return "BUY", 0.45, "Fallback: Acceptable score + sufficient liquidity"
        
        # MARGINAL tokens: low-medium confidence
        elif score >= 25 and liquidity >= 700:
            return "BUY", 0.35, "Fallback: Marginal but worth trying"
        
        # RISKY tokens: low confidence
        elif score >= 20 and liquidity >= 600:
            return "BUY", 0.25, "Fallback: Risky but might work"
        
        # BAD tokens: avoid
        elif score < 15 or liquidity < 500:
            return "SELL", 0.7, "Fallback: Too low score or liquidity"
        
        # UNCERTAIN: try anyway
        else:
            return "BUY", 0.20, "Fallback: Uncertain but give it a shot"
    
    def should_enter(
        self, 
        token_features: Dict,
        min_confidence: float = 0.35  # 🔧 FIX: Default now 0.35 instead of 0.55!
    ) -> Tuple[bool, float, str]:
        """
        Decide if we should enter a position
        
        🔧 FIXED: Now uses lower confidence threshold by default
        
        Args:
            token_features: Dictionary of token features
            min_confidence: Minimum confidence threshold (default 0.35 = 35%)
            
        Returns:
            (should_enter, confidence, reason) tuple
        """
        action, confidence, reason = self.decide(token_features)
        
        # Only enter on BUY signal with sufficient confidence
        should_enter = (action == "BUY" and confidence >= min_confidence)
        
        return should_enter, confidence, reason
    
    def get_model_info(self) -> Dict:
        """Get information about loaded model"""
        if not self.has_model():
            return {
                'loaded': False,
                'message': 'No model loaded'
            }
        
        return {
            'loaded': True,
            'model_id': self.model_id,
            'num_features': len(self.feature_names),
            'features': self.feature_names[:10]  # First 10 features
        }


# =====================================================================
# EXAMPLE USAGE
# =====================================================================

if __name__ == "__main__":
    """Test the AI decision maker"""
    
    print("=" * 80)
    print("🧠 AI DECISION MAKER TEST")
    print("=" * 80)
    
    # Create decision maker (loads latest model)
    ai = AIDecisionMaker()
    
    # Show model info
    info = ai.get_model_info()
    print(f"\n📊 Model Info:")
    for key, value in info.items():
        print(f"   {key}: {value}")
    
    # Test with sample token features
    print(f"\n🧪 Testing decisions...")
    
    test_tokens = [
        {
            'score': 65.5,
            'liquidity': 5000,
            'price': 0.00001234,
            'volume_5m': 1500,
            'holders': 250,
        },
        {
            'score': 35.2,
            'liquidity': 1200,
            'price': 0.00000567,
            'volume_5m': 300,
            'holders': 50,
        },
        {
            'score': 45.8,
            'liquidity': 8000,
            'price': 0.00002345,
            'volume_5m': 2500,
            'holders': 180,
        },
        {
            'score': 25.0,
            'liquidity': 800,
            'price': 0.00000123,
            'volume_5m': 100,
            'holders': 30,
        }
    ]
    
    for i, token in enumerate(test_tokens, 1):
        print(f"\n🪙 Token {i} (Score: {token['score']:.1f}, Liq: ${token['liquidity']:,.0f})")
        
        should_enter, confidence, reason = ai.should_enter(token, min_confidence=0.35)
        
        if should_enter:
            print(f"   ✅ ENTER - {reason}")
        else:
            print(f"   ⏸️  SKIP - {reason}")
    
    print("\n" + "=" * 80)

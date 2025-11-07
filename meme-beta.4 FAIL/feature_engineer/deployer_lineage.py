# feature_engineer/deployer_lineage.py
"""
DEPLOYER LINEAGE TRACKER - Tracks developer rug history

What is deployer lineage?
- Tracks wallet address that deployed the token
- Checks if this dev has created tokens before
- Counts how many previous tokens rugged vs succeeded

Example:
- Dev A: Deployed 10 tokens, 8 rugged, 2 succeeded -> RUG ARTIST (avoid!)
- Dev B: Deployed 5 tokens, 5 succeeded, 0 rugged -> LEGIT DEV (trust more!)

This helps us avoid known scammers!
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import json
from pathlib import Path


class DeployerTracker:
    """
    Tracks deployer history across multiple tokens
    
    Maintains a database of:
    - Which deployers created which tokens
    - Which tokens succeeded vs rugged
    - Pattern recognition (do they always rug after X hours?)
    """
    
    def __init__(self, db_path: str = "deployer_history.json"):
        """
        Initialize deployer tracker
        
        Args:
            db_path: Path to JSON file storing deployer history
        """
        self.db_path = Path(db_path)
        self.deployers = self._load_db()
    
    def _load_db(self) -> Dict:
        """Load deployer database from file"""
        if self.db_path.exists():
            try:
                with open(self.db_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading deployer DB: {e}")
                return {}
        return {}
    
    def _save_db(self):
        """Save deployer database to file"""
        try:
            with open(self.db_path, 'w') as f:
                json.dump(self.deployers, f, indent=2)
        except Exception as e:
            print(f"Error saving deployer DB: {e}")
    
    def record_deployment(self, deployer_address: str, token_mint: str, 
                         token_symbol: str, deployed_at: datetime):
        """
        Record new token deployment
        
        Args:
            deployer_address: Wallet that deployed the token
            token_mint: Mint address of the token
            token_symbol: Token symbol/name
            deployed_at: When token was deployed
        """
        if deployer_address not in self.deployers:
            self.deployers[deployer_address] = {
                'total_deployments': 0,
                'successful_tokens': 0,
                'rugged_tokens': 0,
                'tokens': []
            }
        
        # Add token record
        self.deployers[deployer_address]['tokens'].append({
            'mint': token_mint,
            'symbol': token_symbol,
            'deployed_at': deployed_at.isoformat(),
            'outcome': 'unknown',  # Will be updated later
            'final_mc': 0,
            'peak_mc': 0,
            'lifetime_days': 0
        })
        
        self.deployers[deployer_address]['total_deployments'] += 1
        self._save_db()
    
    def record_outcome(self, token_mint: str, outcome: str, 
                      final_mc: float, peak_mc: float, lifetime_days: float):
        """
        Record final outcome of a token
        
        Args:
            token_mint: Mint address
            outcome: 'success' / 'rug' / 'dead'
            final_mc: Final market cap
            peak_mc: Peak market cap reached
            lifetime_days: How long token lived
        """
        # Find deployer for this token
        for deployer_addr, data in self.deployers.items():
            for token in data['tokens']:
                if token['mint'] == token_mint:
                    # Update token record
                    token['outcome'] = outcome
                    token['final_mc'] = final_mc
                    token['peak_mc'] = peak_mc
                    token['lifetime_days'] = lifetime_days
                    
                    # Update deployer stats
                    if outcome == 'success':
                        data['successful_tokens'] += 1
                    elif outcome == 'rug':
                        data['rugged_tokens'] += 1
                    
                    self._save_db()
                    return
    
    def get_deployer_score(self, deployer_address: str) -> Dict[str, Any]:
        """
        Calculate deployer reputation score
        
        Args:
            deployer_address: Deployer wallet address
        
        Returns:
            Dictionary with:
            - 'score': 0-100 (higher = more trustworthy)
            - 'total_deployments': Total tokens created
            - 'rug_count': Number of rugs
            - 'success_count': Number of successes
            - 'success_rate': Percentage of successes
            - 'avg_lifetime': Average token lifetime
            - 'is_serial_rugger': True if likely scammer
        """
        if deployer_address not in self.deployers:
            # New deployer, no history
            return {
                'score': 50.0,  # Neutral score
                'total_deployments': 0,
                'rug_count': 0,
                'success_count': 0,
                'success_rate': 0.0,
                'avg_lifetime': 0.0,
                'is_serial_rugger': False,
                'risk_level': 'UNKNOWN'
            }
        
        data = self.deployers[deployer_address]
        
        total = data['total_deployments']
        rugs = data['rugged_tokens']
        successes = data['successful_tokens']
        
        # Calculate success rate
        completed = rugs + successes
        success_rate = (successes / completed * 100) if completed > 0 else 0.0
        
        # Calculate average lifetime
        lifetimes = [t['lifetime_days'] for t in data['tokens'] 
                    if t.get('outcome') != 'unknown' and t.get('lifetime_days', 0) > 0]
        avg_lifetime = sum(lifetimes) / len(lifetimes) if lifetimes else 0.0
        
        # Calculate score (0-100)
        score = 50.0  # Start neutral
        
        # Reward successes
        score += successes * 10
        
        # Punish rugs heavily
        score -= rugs * 15
        
        # Reward high success rate
        if success_rate > 80:
            score += 20
        elif success_rate > 60:
            score += 10
        
        # Punish low success rate
        if success_rate < 20 and completed >= 3:
            score -= 30
        
        # Punish short-lived tokens (likely rugs)
        if avg_lifetime < 1 and completed >= 3:
            score -= 20
        
        # Clamp to 0-100
        score = max(0.0, min(100.0, score))
        
        # Determine if serial rugger
        # Serial rugger if: 3+ rugs AND <30% success rate
        is_serial_rugger = (rugs >= 3 and success_rate < 30)
        
        # Determine risk level
        if is_serial_rugger or score < 20:
            risk_level = 'CRITICAL'
        elif score < 40:
            risk_level = 'HIGH'
        elif score < 60:
            risk_level = 'MEDIUM'
        else:
            risk_level = 'LOW'
        
        return {
            'score': round(score, 1),
            'total_deployments': total,
            'rug_count': rugs,
            'success_count': successes,
            'success_rate': round(success_rate, 1),
            'avg_lifetime': round(avg_lifetime, 2),
            'is_serial_rugger': is_serial_rugger,
            'risk_level': risk_level
        }
    
    def get_deployer_patterns(self, deployer_address: str) -> Dict[str, Any]:
        """
        Analyze deployer patterns (for advanced analysis)
        
        Patterns to detect:
        - Always rugs after same duration
        - Always targets same market cap before rug
        - Deploys tokens in batches (farm rugger)
        
        Returns:
            Dictionary with pattern analysis
        """
        if deployer_address not in self.deployers:
            return {}
        
        data = self.deployers[deployer_address]
        tokens = data['tokens']
        
        # Get rug tokens only
        rugs = [t for t in tokens if t.get('outcome') == 'rug']
        
        if len(rugs) < 2:
            return {'has_patterns': False}
        
        # Check if rugs happen at similar times
        rug_times = [t['lifetime_days'] for t in rugs if t.get('lifetime_days', 0) > 0]
        if len(rug_times) >= 3:
            avg_rug_time = sum(rug_times) / len(rug_times)
            # Standard deviation
            variance = sum((t - avg_rug_time) ** 2 for t in rug_times) / len(rug_times)
            std_dev = variance ** 0.5
            
            # If std dev is low, they rug at consistent time
            is_time_pattern = (std_dev < 0.5)  # Within half day
        else:
            is_time_pattern = False
            avg_rug_time = 0
        
        # Check if rugs happen at similar market caps
        rug_mcs = [t['peak_mc'] for t in rugs if t.get('peak_mc', 0) > 0]
        if len(rug_mcs) >= 3:
            avg_rug_mc = sum(rug_mcs) / len(rug_mcs)
            # Check if they all target similar MC
            is_mc_pattern = all(0.5 * avg_rug_mc <= mc <= 2 * avg_rug_mc for mc in rug_mcs)
        else:
            is_mc_pattern = False
            avg_rug_mc = 0
        
        return {
            'has_patterns': is_time_pattern or is_mc_pattern,
            'time_pattern': is_time_pattern,
            'avg_rug_time_days': round(avg_rug_time, 2),
            'mc_pattern': is_mc_pattern,
            'avg_rug_mc': round(avg_rug_mc, 2)
        }


# Global tracker instance
_global_tracker = None

def get_tracker() -> DeployerTracker:
    """Get global deployer tracker instance"""
    global _global_tracker
    if _global_tracker is None:
        _global_tracker = DeployerTracker()
    return _global_tracker


# Convenience functions for REPLACE ME:
"""
# When you discover a new token:

deployer = token.get('deployer_address')
tracker = get_tracker()

# Record the deployment
tracker.record_deployment(
    deployer_address=deployer,
    token_mint=token['mint'],
    token_symbol=token['symbol'],
    deployed_at=datetime.now()
)

# Check deployer history
score_data = tracker.get_deployer_score(deployer)

if score_data['is_serial_rugger']:
    print(f"⚠️  WARNING: This dev has rugged {score_data['rug_count']} times!")
    print(f"   Deployer score: {score_data['score']}/100")
else:
    print(f"✅ Deployer looks OK (score: {score_data['score']}/100)")

# Later, when token dies or succeeds:
tracker.record_outcome(
    token_mint=token['mint'],
    outcome='rug',  # or 'success' or 'dead'
    final_mc=token['market_cap_usd'],
    peak_mc=token['peak_mc_usd'],
    lifetime_days=5.2
)

# Use in ML features:
features['deployer_score'] = score_data['score']
features['deployer_rug_count'] = score_data['rug_count']
features['deployer_success_rate'] = score_data['success_rate']
features['is_serial_rugger'] = 1.0 if score_data['is_serial_rugger'] else 0.0
"""

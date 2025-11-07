# data_pipeline/feature_extractor.py
"""
Feature Extractor - Extract 30+ features for ML model

This extracts comprehensive features from token/pool/trade data
that the ML model uses to make decisions.

Features include:
- Static/token features
- Pool/liquidity features  
- Early trade/momentum features
- Risk heuristics
"""

import logging
import numpy as np
from typing import Dict, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class FeatureExtractor:
    """
    Extracts 30+ features from token state for ML model.
    
    This is the "data preparation" layer that converts raw API data
    into the structured feature vector the ML model expects.
    """
    
    def __init__(self):
        logger.info("🔧 Feature extractor initialized")
    
    async def extract_features(
        self,
        token_state: Dict,  # From TokenMonitor
        pool_data: Dict,  # From Dexscreener
        birdeye_data: Optional[Dict] = None  # From Birdeye (optional enrichment)
    ) -> Dict:
        """
        Extract all features from token/pool/trade data.
        
        Args:
            token_state: TokenTrackingState converted to dict
            pool_data: Pool data from Dexscreener
            birdeye_data: Optional enrichment from Birdeye
        
        Returns:
            Dictionary of features ready for ML model
        """
        features = {}
        
        # === STATIC/TOKEN FEATURES ===
        features.update(self._extract_token_features(token_state))
        
        # === POOL/LIQUIDITY FEATURES ===
        features.update(self._extract_pool_features(pool_data))
        
        # === EARLY TRADE/MOMENTUM FEATURES ===
        features.update(self._extract_trade_features(pool_data, birdeye_data))
        
        # === RISK HEURISTICS ===
        features.update(self._extract_risk_features(token_state, pool_data))
        
        # === METADATA ===
        features['token_mint'] = token_state.get('mint', '')
        features['pair_address'] = pool_data.get('pairAddress', '')
        features['observed_at_iso'] = datetime.now(timezone.utc).isoformat()
        features['data_quality'] = self._calculate_data_quality(features)
        
        logger.debug(f"✅ Extracted {len(features)} features for {token_state.get('symbol', 'UNKNOWN')}")
        
        return features
    
    def _extract_token_features(self, token_state: Dict) -> Dict:
        """
        Extract static token features.
        
        These are properties of the token itself that don't change.
        """
        features = {}
        
        # Basic token info
        features['decimals'] = token_state.get('decimals', 9)
        features['total_supply'] = token_state.get('supply', 0)
        
        # Symbol/name entropy (measure of randomness - scam tokens have random names)
        symbol = token_state.get('symbol', '')
        name = token_state.get('name', '')
        features['symbol_length'] = len(symbol)
        features['name_length'] = len(name)
        features['symbol_entropy'] = self._calculate_entropy(symbol)
        features['name_entropy'] = self._calculate_entropy(name)
        
        # Authority status
        mint_auth = token_state.get('mint_authority')
        freeze_auth = token_state.get('freeze_authority')
        
        features['mint_authority_revoked'] = 1 if (mint_auth is None or mint_auth == '') else 0
        features['freeze_authority_disabled'] = 1 if (freeze_auth is None or freeze_auth == '') else 0
        
        # Deployer info
        features['deployer'] = token_state.get('deployer', '')
        
        # Age
        discovered_at = token_state.get('discovered_at')
        if discovered_at:
            if isinstance(discovered_at, str):
                discovered_at = datetime.fromisoformat(discovered_at)
            age_seconds = (datetime.now(timezone.utc) - discovered_at).total_seconds()
            features['age_seconds'] = age_seconds
            features['age_minutes'] = age_seconds / 60
        else:
            features['age_seconds'] = 0
            features['age_minutes'] = 0
        
        return features
    
    def _extract_pool_features(self, pool_data: Dict) -> Dict:
        """
        Extract pool/liquidity features.
        
        These describe the liquidity pool and initial conditions.
        """
        features = {}
        
        # Liquidity
        liquidity = pool_data.get('liquidity', {})
        features['usd_liquidity'] = float(liquidity.get('usd', 0))
        features['base_liquidity'] = float(liquidity.get('base', 0))
        features['quote_liquidity'] = float(liquidity.get('quote', 0))
        
        # Initial price
        features['initial_price'] = float(pool_data.get('priceUsd', 0))
        
        # FDV / Market Cap
        features['fdv'] = float(pool_data.get('fdv', 0))
        features['market_cap'] = float(pool_data.get('marketCap', 0))
        
        # LP info (if available)
        # Note: Dexscreener doesn't always provide this, may need RPC call
        features['lp_burned'] = 0  # Placeholder - need RPC to check
        features['lp_locked'] = 0  # Placeholder - need RPC to check
        
        # DEX info
        features['dex_name'] = pool_data.get('dexId', 'unknown')
        
        # Pair age (time since pool created)
        pair_created_at = pool_data.get('pairCreatedAt')
        if pair_created_at:
            pair_age = (datetime.now(timezone.utc).timestamp() * 1000 - pair_created_at) / 1000
            features['pair_age_seconds'] = pair_age
        else:
            features['pair_age_seconds'] = 0
        
        return features
    
    def _extract_trade_features(self, pool_data: Dict, birdeye_data: Optional[Dict]) -> Dict:
        """
        Extract early trade and momentum features.
        
        These describe recent trading activity and momentum.
        """
        features = {}
        
        # Transaction counts
        txns = pool_data.get('txns', {})
        
        # 5 minute window
        m5 = txns.get('m5', {})
        features['buy_count_5m'] = m5.get('buys', 0)
        features['sell_count_5m'] = m5.get('sells', 0)
        
        # 1 hour window
        h1 = txns.get('h1', {})
        features['buy_count_1h'] = h1.get('buys', 0)
        features['sell_count_1h'] = h1.get('sells', 0)
        
        # 24 hour window
        h24 = txns.get('h24', {})
        features['buy_count_24h'] = h24.get('buys', 0)
        features['sell_count_24h'] = h24.get('sells', 0)
        
        # Buy/sell ratio
        total_buys = features['buy_count_24h']
        total_sells = features['sell_count_24h']
        if total_sells > 0:
            features['buy_sell_ratio'] = total_buys / total_sells
        else:
            features['buy_sell_ratio'] = total_buys if total_buys > 0 else 0
        
        # Volume
        volume = pool_data.get('volume', {})
        features['volume_5m'] = float(volume.get('m5', 0))
        features['volume_1h'] = float(volume.get('h1', 0))
        features['volume_24h'] = float(volume.get('h24', 0))
        
        # Price changes
        price_change = pool_data.get('priceChange', {})
        features['price_change_5m'] = float(price_change.get('m5', 0))
        features['price_change_1h'] = float(price_change.get('h1', 0))
        features['price_change_24h'] = float(price_change.get('h24', 0))
        
        # If we have Birdeye data, add unique trader counts
        if birdeye_data:
            features['unique_buyers_24h'] = birdeye_data.get('uniqueBuyers', 0)
            features['unique_sellers_24h'] = birdeye_data.get('uniqueSellers', 0)
            
            # Buyer/seller diversity
            total_unique = features['unique_buyers_24h'] + features['unique_sellers_24h']
            if total_unique > 0:
                features['buyer_pct'] = features['unique_buyers_24h'] / total_unique
            else:
                features['buyer_pct'] = 0.5
        else:
            # Defaults if no Birdeye data
            features['unique_buyers_24h'] = 0
            features['unique_sellers_24h'] = 0
            features['buyer_pct'] = 0.5
        
        # Momentum indicators
        # - Volume acceleration (5m vs 1h vs 24h)
        if features['volume_24h'] > 0:
            features['volume_1h_vs_24h_ratio'] = features['volume_1h'] / (features['volume_24h'] / 24)
        else:
            features['volume_1h_vs_24h_ratio'] = 0
        
        if features['volume_1h'] > 0:
            features['volume_5m_vs_1h_ratio'] = features['volume_5m'] / (features['volume_1h'] / 12)
        else:
            features['volume_5m_vs_1h_ratio'] = 0
        
        # Price momentum (micro-trends)
        # - If 5m change > 1h change → accelerating
        features['price_momentum_5m_1h'] = features['price_change_5m'] - features['price_change_1h']
        
        return features
    
    def _extract_risk_features(self, token_state: Dict, pool_data: Dict) -> Dict:
        """
        Extract risk heuristic features.
        
        These are signals that may indicate risk (but not hard blocks).
        """
        features = {}
        
        # Liquidity / Market Cap ratio
        liquidity = pool_data.get('liquidity', {}).get('usd', 0)
        mc = pool_data.get('marketCap', 0)
        
        if mc > 0:
            features['liq_mc_ratio'] = liquidity / mc
        else:
            features['liq_mc_ratio'] = 0
        
        # Red flags (set to 1 if suspicious)
        features['mint_authority_active'] = 1 - token_state.get('mint_authority_revoked', 0)
        features['freeze_authority_active'] = 1 - token_state.get('freeze_authority_disabled', 0)
        
        # Very low liquidity flag
        features['very_low_liquidity'] = 1 if liquidity < 5000 else 0
        
        # Very high concentration flag (if we had holder data)
        # Placeholder for now
        features['high_concentration_risk'] = 0
        
        return features
    
    def _calculate_entropy(self, text: str) -> float:
        """
        Calculate Shannon entropy of a string.
        
        Higher entropy = more random (scam tokens often have random names).
        Lower entropy = more structured (legit tokens have real names).
        
        Args:
            text: String to calculate entropy for
        
        Returns:
            Entropy value (0 = no entropy, higher = more random)
        """
        if not text:
            return 0.0
        
        # Count character frequencies
        from collections import Counter
        freq = Counter(text.lower())
        
        # Calculate probabilities
        length = len(text)
        probs = [count / length for count in freq.values()]
        
        # Calculate entropy
        entropy = -sum(p * np.log2(p) for p in probs if p > 0)
        
        return entropy
    
    def _calculate_data_quality(self, features: Dict) -> str:
        """
        Calculate overall data quality score.
        
        This helps identify if we're missing important data.
        
        Returns:
            'complete', 'partial', or 'poor'
        """
        required_fields = [
            'decimals', 'usd_liquidity', 'initial_price',
            'buy_count_24h', 'sell_count_24h', 'volume_24h'
        ]
        
        missing = []
        for field in required_fields:
            value = features.get(field, 0)
            if value == 0 or value is None:
                missing.append(field)
        
        if not missing:
            return 'complete'
        elif len(missing) <= 2:
            return 'partial'
        else:
            return 'poor'
    
    def format_for_ml_agent(self, features: Dict) -> Dict:
        """
        Format features for the existing MLAgent.
        
        The MLAgent expects certain field names, so we map our features
        to the format it understands.
        
        Args:
            features: Extracted features dictionary
        
        Returns:
            Dictionary formatted for MLAgent.decide_entry()
        """
        # Map our features to MLAgent's expected format
        ml_format = {
            # Basic info
            'mint': features.get('token_mint', ''),
            'symbol': features.get('symbol', 'UNKNOWN'),
            'source': 'realtime_pipeline',  # Mark as coming from new pipeline
            
            # Price & Market
            'price_usd': features.get('initial_price', 0),
            'market_cap_usd': features.get('market_cap', 0),
            'liquidity_usd': features.get('usd_liquidity', 0),
            
            # Volume
            'volume_24h_usd': features.get('volume_24h', 0),
            'volume_1h_usd': features.get('volume_1h', 0),
            
            # Trading activity
            'buy_count_24h': features.get('buy_count_24h', 0),
            'sell_count_24h': features.get('sell_count_24h', 0),
            'buy_sell_ratio': features.get('buy_sell_ratio', 0),
            
            # Unique traders
            'unique_buyers_24h': features.get('unique_buyers_24h', 0),
            'unique_sellers_24h': features.get('unique_sellers_24h', 0),
            
            # Price changes
            'price_change_1h': features.get('price_change_1h', 0),
            'price_change_24h': features.get('price_change_24h', 0),
            
            # Age
            'age_minutes': features.get('age_minutes', 0),
            
            # Volume authenticity (calculate from diversity)
            'volume_authenticity_score': self._calculate_volume_authenticity(features),
            
            # Trades per minute (estimate)
            'trades_per_minute': self._estimate_trades_per_minute(features),
        }
        
        return ml_format
    
    def _calculate_volume_authenticity(self, features: Dict) -> float:
        """
        Calculate volume authenticity score (0-100).
        
        Higher = more real volume
        Lower = likely wash trading
        """
        score = 100.0
        
        # Check 1: Volume per unique trader
        volume = features.get('volume_24h', 0)
        unique_buyers = features.get('unique_buyers_24h', 0)
        unique_sellers = features.get('unique_sellers_24h', 0)
        total_unique = unique_buyers + unique_sellers
        
        if total_unique > 0:
            avg_volume_per_trader = volume / total_unique
            # If average trader does >$5k, suspicious
            if avg_volume_per_trader > 5000:
                penalty = min(40, (avg_volume_per_trader / 5000) * 20)
                score -= penalty
        elif volume > 0:
            # No unique traders but has volume = fake
            score = 0
        
        # Check 2: Buyer/seller balance
        buyer_pct = features.get('buyer_pct', 0.5)
        # Very imbalanced = suspicious
        if buyer_pct < 0.3 or buyer_pct > 0.85:
            score -= 20
        
        return max(0, min(100, score))
    
    def _estimate_trades_per_minute(self, features: Dict) -> float:
        """
        Estimate trades per minute from 5-minute data.
        """
        buys_5m = features.get('buy_count_5m', 0)
        sells_5m = features.get('sell_count_5m', 0)
        total_5m = buys_5m + sells_5m
        
        return total_5m / 5.0 if total_5m > 0 else 0.0

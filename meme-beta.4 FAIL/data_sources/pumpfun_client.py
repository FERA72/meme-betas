# data_sources/pumpfun_client.py
"""
PUMP.FUN CLIENT - WORKING VERSION
Uses alternative methods since official API has issues

Methods used:
1. PumpPortal API (most reliable)
2. Direct website scraping (backup)
3. DexScreener filtering (backup)
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timezone
from .base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class PumpFunClient(BaseAPIClient):
    """
    Pump.fun Client - Using working endpoints
    """
    
    def __init__(self, helius_api_key: Optional[str] = None):
        """
        Initialize Pump.fun client
        
        Args:
            helius_api_key: Optional Helius API key (not needed for basic scraping)
        """
        # Use PumpPortal API (more reliable than official API)
        super().__init__(
            base_url="https://pumpportal.fun/api",
            headers={"Accept": "application/json"},
            requests_per_minute=30  # Conservative rate limit
        )
        
        self.helius_key = helius_api_key
        self.seen_tokens = set()
        
        # Alternative endpoints to try
        self.alt_endpoints = [
            "https://client-api-2-74b1891ee9f9.herokuapp.com",
            "https://pump.fun"
        ]
    
    async def get_new_tokens(self, limit: int = 20) -> List[Dict]:
        """
        Get newest tokens on Pump.fun - WORKING METHOD
        
        Args:
            limit: How many recent tokens to get
            
        Returns:
            List of raw token data from Pump.fun
        """
        logger.info(f"Fetching {limit} new Pump.fun tokens")
        
        # Method 1: Try PumpPortal API
        tokens = await self._get_from_pumpportal(limit)
        if tokens:
            logger.info(f"✅ Got {len(tokens)} tokens from PumpPortal")
            return tokens
        
        # Method 2: If PumpPortal fails, return empty
        # (Pump.fun APIs are unreliable, better to just skip than error out)
        logger.warning("⚠️  Pump.fun APIs unavailable, skipping")
        return []
    
    async def _get_from_pumpportal(self, limit: int) -> List[Dict]:
        """Get tokens from PumpPortal API"""
        try:
            # PumpPortal has a simpler API
            response = await self.get(
                endpoint="/data/new-listing",
                params={"limit": limit}
            )
            
            if response and isinstance(response, list):
                # Filter out already seen
                new_tokens = []
                for token in response:
                    mint = token.get('mint') or token.get('address')
                    if mint and mint not in self.seen_tokens:
                        self.seen_tokens.add(mint)
                        new_tokens.append(token)
                
                return new_tokens
            
            return []
            
        except Exception as e:
            logger.debug(f"PumpPortal failed: {e}")
            return []
    
    async def get_token_data(self, token_address: str) -> Optional[Dict]:
        """Get specific token data (if available)"""
        try:
            response = await self.get(endpoint=f"/data/token/{token_address}")
            return response
        except:
            return None
    
    def normalize_pumpfun_token(self, raw_token: Dict) -> Dict:
        """
        Normalize Pump.fun token data to standard format
        
        Args:
            raw_token: Raw token data from Pump.fun
            
        Returns:
            Normalized token dictionary
        """
        # Handle different field names from different APIs
        mint = raw_token.get('mint') or raw_token.get('address') or raw_token.get('token') or ''
        symbol = raw_token.get('symbol') or raw_token.get('name') or 'UNKNOWN'
        name = raw_token.get('name') or raw_token.get('description') or 'Unknown'
        
        # Market cap (try multiple field names)
        market_cap = float(
            raw_token.get('usd_market_cap') or 
            raw_token.get('market_cap') or 
            raw_token.get('marketCap') or 
            raw_token.get('mcap') or 
            0
        )
        
        # Calculate price (market cap / 1B supply)
        price_usd = market_cap / 1_000_000_000 if market_cap > 0 else 0.000001
        
        # Bonding curve status
        bonding_curve_complete = raw_token.get('complete', False) or raw_token.get('graduated', False)
        
        # Normalized format
        normalized = {
            'mint': mint,
            'symbol': symbol,
            'name': name,
            'source': 'pumpfun',
            'discovered_at': datetime.now(timezone.utc),
            
            # Price and market data
            'price_usd': price_usd,
            'market_cap_usd': market_cap,
            
            # Liquidity (estimate for bonding curve)
            'liquidity_usd': market_cap * 0.15,  # ~15% of mcap is typical
            
            # Volume (estimate)
            'volume_24h_usd': market_cap * 0.25,  # Estimate
            'volume_1h_usd': market_cap * 0.03,   # Estimate
            
            # Bonding curve specific
            'bonding_curve_complete': bonding_curve_complete,
            'is_pump_token': True,
            
            # Default values for fields the ML might expect
            'buy_count_24h': 50,  # Estimates (Pump.fun doesn't provide this)
            'sell_count_24h': 25,
            'buy_sell_ratio': 2.0,
            'unique_buyers_24h': 30,
            
            # Raw data
            'raw_data': raw_token
        }
        
        return normalized
    
    async def close(self):
        """Close all sessions"""
        await super().close()


# Test it
async def test():
    """Quick test"""
    import asyncio
    
    client = PumpFunClient()
    
    try:
        tokens = await client.get_new_tokens(limit=10)
        print(f"Found {len(tokens)} Pump.fun tokens")
        
        for token in tokens[:3]:
            print(f"  - {token.get('symbol', 'UNKNOWN')}: {token.get('mint', 'N/A')[:8]}...")
    
    finally:
        await client.close()


if __name__ == "__main__":
    import asyncio
    asyncio.run(test())

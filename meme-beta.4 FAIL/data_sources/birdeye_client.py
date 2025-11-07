# data_sources/birdeye_client.py
"""
BIRDEYE API CLIENT - RATE LIMIT SAFE
Uses conservative rate limiting to avoid compute unit errors
"""

import logging
from typing import Dict, List, Optional
from .base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class BirdEyeClient(BaseAPIClient):
    """
    BirdEye API Client - With safe rate limiting
    
    FREE TIER LIMITS:
    - 100 requests per minute
    - BUT compute units per request vary
    - We use conservative limits to stay safe
    """
    
    def __init__(self, api_key: str = "ee063c7ec72c40e6bd99caa112da802a"):
        """
        Initialize BirdEye client
        
        Args:
            api_key: Your BirdEye API key (default provided)
        """
        headers = {
            "X-API-KEY": api_key,
            "Accept": "application/json"
        }
        
        # Initialize parent class with CONSERVATIVE rate limit
        super().__init__(
            base_url="https://public-api.birdeye.so",
            headers=headers,
            requests_per_minute=20  # REDUCED from 100 to avoid compute unit limits
        )
    
    async def get_trending_tokens(
        self,
        time_frame: str = "1h",
        limit: int = 20  # REDUCED from 50
    ) -> List[Dict]:
        """
        Get trending tokens - RATE LIMIT SAFE
        
        Args:
            time_frame: "15m", "1h", "4h", "24h"
            limit: Max tokens (reduced to 20 to save compute units)
            
        Returns:
            List of trending token dictionaries
        """
        logger.info(f"Fetching {limit} trending tokens ({time_frame})")
        
        response = await self.get(
            endpoint="/defi/token_trending",
            params={
                "chain": "solana",
                "time_frame": time_frame,
                "sort_by": "percent",
                "sort_type": "desc",
                "offset": 0,
                "limit": limit
            },
            timeout=20  # Longer timeout
        )
        
        if not response:
            logger.warning("Failed to get trending tokens")
            return []
        
        # Check for rate limit error in response
        if not response.get('success', True):
            error_msg = response.get('message', '')
            if 'limit' in error_msg.lower():
                logger.warning(f"BirdEye rate limit: {error_msg}")
                return []
        
        # Extract items
        items = response.get('data', {}).get('items', [])
        logger.info(f"✅ Got {len(items)} trending tokens")
        return items
    
    async def get_token_overview(self, token_address: str) -> Optional[Dict]:
        """Get complete token overview"""
        logger.debug(f"Getting token overview for {token_address[:8]}...")
        
        response = await self.get(
            endpoint="/defi/token_overview",
            params={"address": token_address, "chain": "solana"},
            timeout=15
        )
        
        if not response or not response.get('success', True):
            return None
        
        return response.get('data')
    
    async def get_token_trade_data(self, token_address: str) -> Optional[Dict]:
        """Get trading statistics - SKIP IF RATE LIMITED"""
        # Skip trade data enrichment if we're being rate limited
        # (This is less critical than getting the initial token list)
        try:
            response = await self.get(
                endpoint="/defi/v3/token/trade-data/single",
                params={"address": token_address, "chain": "solana"},
                timeout=10
            )
            
            if not response or not response.get('success', True):
                return None
            
            return response.get('data')
        
        except Exception:
            # Silently skip on error to avoid breaking the whole scan
            return None
    
    async def get_token_security(self, token_address: str) -> Optional[Dict]:
        """Get security info - SKIP IF RATE LIMITED"""
        # Skip security enrichment if we're being rate limited
        try:
            response = await self.get(
                endpoint="/defi/token_security",
                params={"address": token_address, "chain": "solana"},
                timeout=10
            )
            
            if not response or not response.get('success', True):
                return None
            
            return response.get('data')
        
        except Exception:
            # Silently skip on error
            return None
    
    async def get_recent_transactions(
        self,
        token_address: str,
        limit: int = 20  # REDUCED from 50
    ) -> List[Dict]:
        """Get recent transactions - REDUCED LIMIT"""
        try:
            response = await self.get(
                endpoint="/defi/txs/token",
                params={
                    "address": token_address,
                    "chain": "solana",
                    "limit": limit,
                    "offset": 0
                },
                timeout=10
            )
            
            if not response or not response.get('success', True):
                return []
            
            return response.get('data', {}).get('items', [])
        
        except Exception:
            return []

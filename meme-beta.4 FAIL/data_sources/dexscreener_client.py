# data_sources/dexscreener_client.py
"""
DEXSCREENER API CLIENT - CLOUDFLARE SAFE
Uses proper headers and conservative rate limiting to avoid blocks
"""

import logging
import asyncio
from typing import Dict, List, Optional
from .base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class DexScreenerClient(BaseAPIClient):
    """
    DexScreener API Client - With Cloudflare protection bypass
    
    NOTE: DexScreener uses Cloudflare which sometimes blocks bots
    We use realistic headers and conservative rate limiting
    """
    
    def __init__(self):
        """
        Initialize DexScreener client
        No API key needed - it's free!
        """
        # Extra headers to look more like a real browser
        headers = {
            "Accept": "application/json",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
        
        # Initialize parent class
        super().__init__(
            base_url="https://api.dexscreener.com",
            headers=headers,
            requests_per_minute=30  # Conservative to avoid Cloudflare
        )
        
        # Add small delay between requests
        self.request_delay = 1.0  # 1 second delay
        self.last_request_time = 0
    
    async def _rate_limited_get(self, endpoint: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """
        Make a rate-limited GET request with delay
        
        This helps avoid Cloudflare blocks by not spamming requests
        """
        import time
        
        # Wait if we made a request recently
        now = time.time()
        time_since_last = now - self.last_request_time
        if time_since_last < self.request_delay:
            wait_time = self.request_delay - time_since_last
            await asyncio.sleep(wait_time)
        
        # Make request
        response = await self.get(endpoint, params)
        
        # Update last request time
        self.last_request_time = time.time()
        
        return response
    
    async def get_trending_pairs(self) -> List[Dict]:
        """
        Get trending pairs - WITH CLOUDFLARE PROTECTION
        
        Returns:
            List of raw trending pair data
        """
        logger.info("Fetching trending pairs from DexScreener")
        
        try:
            response = await self._rate_limited_get(endpoint="/latest/dex/trending")
            
            if not response:
                logger.warning("DexScreener: No response (possibly Cloudflare block)")
                return []
            
            # Filter for Solana pairs only
            pairs = response.get('pairs', [])
            solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
            
            logger.info(f"✅ Got {len(solana_pairs)} Solana trending pairs")
            return solana_pairs
        
        except Exception as e:
            logger.warning(f"DexScreener error: {str(e)[:100]}")
            return []
    
    async def search_pairs(self, query: str) -> List[Dict]:
        """
        Search for pairs - WITH RATE LIMITING
        
        Args:
            query: Search term
            
        Returns:
            List of raw pair data matching search
        """
        logger.info(f"Searching DexScreener for: {query}")
        
        try:
            response = await self._rate_limited_get(
                endpoint="/latest/dex/search",
                params={"q": query}
            )
            
            if not response:
                return []
            
            # Filter for Solana
            pairs = response.get('pairs', [])
            solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
            
            logger.info(f"✅ Found {len(solana_pairs)} Solana pairs")
            return solana_pairs
        
        except Exception as e:
            logger.debug(f"DexScreener search error: {e}")
            return []
    
    async def get_pair_by_address(self, pair_address: str) -> Optional[Dict]:
        """
        Get specific pair data - WITH RATE LIMITING
        
        Args:
            pair_address: Pair address
            
        Returns:
            Raw pair data
        """
        try:
            response = await self._rate_limited_get(
                endpoint=f"/latest/dex/pairs/solana/{pair_address}"
            )
            
            if not response:
                return None
            
            return response.get('pair')
        
        except Exception:
            return None
    
    async def get_token_pairs(self, token_address: str) -> List[Dict]:
        """
        Get all pairs for a token - WITH RATE LIMITING
        
        Args:
            token_address: Token mint address
            
        Returns:
            List of raw pair data for this token
        """
        try:
            response = await self._rate_limited_get(
                endpoint=f"/latest/dex/tokens/{token_address}"
            )
            
            if not response:
                return []
            
            pairs = response.get('pairs', [])
            # Filter for Solana only
            solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
            
            return solana_pairs
        
        except Exception:
            return []

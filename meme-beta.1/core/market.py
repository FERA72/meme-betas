# core/market.py
# Advanced market data fetcher with caching and enhanced features
import asyncio
import aiohttp
from typing import Dict, Optional, List
from datetime import datetime, timezone, timedelta
from .config import MAX_CONCURRENT_REQUESTS

# DexScreener API
DEX_TOKEN = "https://api.dexscreener.com/latest/dex/tokens/{mint}"

# Cache: (mint, pair) -> (data, timestamp)
_market_cache: Dict[str, tuple] = {}
CACHE_TTL_SECONDS = 600  # 10 minutes

class MarketClient:
    """Async DexScreener client with caching and rate limiting"""
    
    def __init__(self):
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self.session: Optional[aiohttp.ClientSession] = None
        self.consecutive_429s = 0
        
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=20)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _to_float(self, v) -> float:
        """Safely convert to float"""
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0
    
    def _get_from_cache(self, mint: str) -> Optional[Dict]:
        """Check cache for recent data"""
        if mint in _market_cache:
            data, timestamp = _market_cache[mint]
            if (datetime.now() - timestamp).total_seconds() < CACHE_TTL_SECONDS:
                return data
            else:
                del _market_cache[mint]
        return None
    
    def _add_to_cache(self, mint: str, data: Dict):
        """Add data to cache"""
        _market_cache[mint] = (data, datetime.now())
    
    async def fetch_market(self, mint: str) -> Optional[Dict]:
        """
        Fetch comprehensive market data from DexScreener.
        Returns dict with all features needed for regime-aware scoring.
        """
        # Check cache first
        cached = self._get_from_cache(mint)
        if cached:
            return cached
        
        async with self.semaphore:
            session = await self.get_session()
            
            try:
                url = DEX_TOKEN.format(mint=mint)
                async with session.get(url) as response:
                    if response.status == 429:
                        self.consecutive_429s += 1
                        await asyncio.sleep(min(2 ** self.consecutive_429s, 30))
                        return None
                    
                    self.consecutive_429s = 0
                    response.raise_for_status()
                    data = await response.json()
                    
                    pairs = data.get("pairs") or []
                    if not pairs:
                        return None
                    
                    # Sort by liquidity, take most liquid
                    pairs.sort(
                        key=lambda p: self._to_float((p.get("liquidity") or {}).get("usd")),
                        reverse=True
                    )
                    p = pairs[0]
                    
                    # Extract all data
                    result = self._extract_features(p, mint)
                    
                    # Cache it
                    self._add_to_cache(mint, result)
                    
                    return result
                    
            except Exception as e:
                print(f"[Market] Error fetching {mint[:8]}: {e}")
                return None
    
    def _extract_features(self, pair: Dict, mint: str) -> Dict:
        """Extract all features from DexScreener pair data"""
        base = pair.get("baseToken") or {}
        liq = pair.get("liquidity") or {}
        vol = pair.get("volume") or {}
        txns = pair.get("txns") or {}
        
        # Basic info
        symbol = base.get("symbol") or "UNKNOWN"
        mint_addr = base.get("address") or mint
        pair_addr = pair.get("pairAddress")
        
        # Liquidity and market cap
        liq_usd = self._to_float(liq.get("usd"))
        mc_usd = self._to_float(pair.get("fdv") or pair.get("marketCap"))
        
        # Age
        age_min = None
        created_ms = pair.get("pairCreatedAt")
        if created_ms:
            ts = datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
            age_min = (datetime.now(timezone.utc) - ts).total_seconds() / 60.0
        
        # Volume data
        vol_m5 = self._to_float(vol.get("m5"))
        vol_m15 = self._to_float(vol.get("m15"))
        vol_h1 = self._to_float(vol.get("h1"))
        vol_h6 = self._to_float(vol.get("h6"))
        vol_h24 = self._to_float(vol.get("h24"))
        
        # Transaction data
        m5_txns = txns.get("m5") or {}
        m15_txns = txns.get("m15") or {}
        h1_txns = txns.get("h1") or {}
        h6_txns = txns.get("h6") or {}
        h24_txns = txns.get("h24") or {}
        
        buys_m5 = int(m5_txns.get("buys") or 0)
        sells_m5 = int(m5_txns.get("sells") or 0)
        buys_m15 = int(m15_txns.get("buys") or 0)
        sells_m15 = int(m15_txns.get("sells") or 0)
        buys_h1 = int(h1_txns.get("buys") or 0)
        sells_h1 = int(h1_txns.get("sells") or 0)
        buys_h24 = int(h24_txns.get("buys") or 0)
        sells_h24 = int(h24_txns.get("sells") or 0)
        
        # Price info
        price_usd = self._to_float(pair.get("priceUsd"))
        price_change_h24 = self._to_float(pair.get("priceChange", {}).get("h24"))
        
        # URLs
        pair_url = pair.get("url")
        
        # Holder info (if available)
        # Note: DexScreener doesn't always have this, would need separate API
        holders = 0  # Placeholder - would need Helius DAS or similar
        
        return {
            # Basic info
            "symbol": symbol,
            "mint": mint_addr,
            "pair_address": pair_addr,
            "pair_url": pair_url,
            
            # Core metrics
            "liq_usd": liq_usd,
            "mcap_usd": mc_usd,
            "price_usd": price_usd,
            "age_min": age_min,
            
            # Volume across timeframes
            "vol_m5_usd": vol_m5,
            "vol_m15_usd": vol_m15,
            "vol_h1_usd": vol_h1,
            "vol_h6_usd": vol_h6,
            "vol_h24_usd": vol_h24,
            
            # Transactions (buys/sells)
            "buys_m5": buys_m5,
            "sells_m5": sells_m5,
            "buys_m15": buys_m15,
            "sells_m15": sells_m15,
            "buys_h1": buys_h1,
            "sells_h1": sells_h1,
            "buys_h24": buys_h24,
            "sells_h24": sells_h24,
            
            # Price changes
            "price_change_h24": price_change_h24,
            
            # Holder info (placeholder)
            "holders": holders,
            "holder_delta_15m": 0,  # Would need historical data
        }
    
    async def fetch_markets_batch(self, mints: List[str]) -> Dict[str, Optional[Dict]]:
        """Fetch multiple markets concurrently"""
        tasks = {mint: self.fetch_market(mint) for mint in mints}
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        return dict(zip(tasks.keys(), results))

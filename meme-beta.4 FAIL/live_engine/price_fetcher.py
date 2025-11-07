# live_engine/price_fetcher.py
"""
PRICE FETCHER - Fetches REAL prices from DexScreener

This fixes the price bug where wrong prices were being fetched.
Now properly parses DexScreener API and gets accurate prices.

USAGE:
    from live_engine.price_fetcher import PriceFetcher
    
    fetcher = PriceFetcher()
    price = await fetcher.get_price(mint_address)
"""

import asyncio  # For async operations
import aiohttp  # For HTTP requests
import logging  # Logging
import os
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Optional, Tuple  # Type hints

# Setup logger
logger = logging.getLogger(__name__)


class PriceFetcher:
    """
    Fetches REAL token prices from DexScreener API
    
    This properly:
    - Filters for Raydium pairs on Solana
    - Sorts by liquidity (most liquid = most accurate)
    - Converts prices correctly
    - Has error handling and timeouts
    """
    
    def __init__(self):
        """Initialize the price fetcher"""
        self.session: Optional[aiohttp.ClientSession] = None
        self.birdeye_key = os.getenv("BIRDEYE_API_KEY")
        self.birdeye_chain = os.getenv("BIRDEYE_CHAIN", "solana")
        self.birdeye_base_url = "https://public-api.birdeye.so"
        self._birdeye_backoff: Dict[str, datetime] = {}
        self._birdeye_backoff_seconds = int(os.getenv("BIRDEYE_BACKOFF_SECONDS", "45"))
        self._dex_no_pair_logged: set[str] = set()
        self._dex_backoff_until: Optional[datetime] = None
        self._dex_backoff_logged = False
        self._last_dex_request: Optional[datetime] = None
        self._dex_request_interval = float(os.getenv("DEXSCREENER_MIN_INTERVAL", "0.35"))
        self.pumpfun_base_url = "https://frontend-api-v3.pump.fun/coins"
        self._pumpfun_price_cache: Dict[str, Tuple[float, datetime]] = {}
        self._pumpfun_cache_ttl = timedelta(seconds=int(os.getenv("PUMPFUN_PRICE_CACHE_SECONDS", "15")))
        self._pumpfun_decimals = int(os.getenv("PUMPFUN_DECIMALS", "6"))
    
    async def get_session(self) -> aiohttp.ClientSession:
        """
        Get or create HTTP session
        
        Returns:
            aiohttp session for making requests
        """
        # Create new session if needed
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Close HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _should_skip_birdeye(self, mint: str) -> bool:
        if not self._birdeye_backoff_seconds:
            return False
        last = self._birdeye_backoff.get(mint)
        if not last:
            return False
        return (datetime.now(timezone.utc) - last) < timedelta(seconds=self._birdeye_backoff_seconds)
    
    def _record_birdeye_failure(self, mint: str) -> None:
        self._birdeye_backoff[mint] = datetime.now(timezone.utc)
    
    def _clear_birdeye_failure(self, mint: str) -> None:
        self._birdeye_backoff.pop(mint, None)
    
    def _build_birdeye_headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.birdeye_key:
            headers["X-API-KEY"] = self.birdeye_key
        if self.birdeye_chain:
            headers["X-Chain"] = self.birdeye_chain
        return headers
    
    def _log_no_pairs(self, mint: str) -> None:
        """Avoid spamming the log when DexScreener has no pairs yet."""
        if mint in self._dex_no_pair_logged:
            logger.debug("No DexScreener pairs for %s", mint[:8])
        else:
            # Changed from INFO to DEBUG - this is normal for very new tokens
            logger.debug("No DexScreener pairs for %s - falling back to secondary sources", mint[:8])
            self._dex_no_pair_logged.add(mint)

    def _should_skip_dexscreener(self) -> bool:
        if not self._dex_backoff_until:
            return False
        if datetime.now(timezone.utc) < self._dex_backoff_until:
            return True
        self._dex_backoff_until = None
        self._dex_backoff_logged = False
        return False

    def _record_dex_backoff(self, seconds: int) -> None:
        self._dex_backoff_until = datetime.now(timezone.utc) + timedelta(seconds=seconds)
        if not self._dex_backoff_logged:
            logger.warning("DexScreener rate limit hit (429). Backing off for %s seconds.", seconds)
            self._dex_backoff_logged = True

    async def _throttle_dex_request(self) -> None:
        if not self._dex_request_interval:
            return
        now = datetime.now(timezone.utc)
        if self._last_dex_request:
            elapsed = (now - self._last_dex_request).total_seconds()
            wait = self._dex_request_interval - elapsed
            if wait > 0:
                await asyncio.sleep(wait)
        self._last_dex_request = datetime.now(timezone.utc)
    
    async def _fetch_birdeye_price(
        self,
        mint: str,
        session: Optional[aiohttp.ClientSession],
        fallback: Optional[float] = None,
    ) -> Optional[float]:
        if not self.birdeye_key:
            return fallback
        if self._should_skip_birdeye(mint):
            return fallback
        
        client = session or await self.get_session()
        headers = self._build_birdeye_headers()
        params = {"address": mint}
        if self.birdeye_chain:
            params["chain"] = self.birdeye_chain
        
        timeout = aiohttp.ClientTimeout(total=6)
        url = f"{self.birdeye_base_url}/defi/price"
        
        try:
            async with client.get(url, params=params, headers=headers, timeout=timeout) as resp:
                if resp.status != 200:
                    preview = (await resp.text())[:200].replace("\n", " ")
                    logger.warning(f"Birdeye price {resp.status} for {mint[:8]}: {preview}")
                    self._record_birdeye_failure(mint)
                    return fallback
                
                data = await resp.json()
                if not data.get("success"):
                    logger.warning(f"Birdeye price response not successful for {mint[:8]}")
                    self._record_birdeye_failure(mint)
                    return fallback
                
                value = data.get("data", {}).get("value")
                try:
                    price = float(value)
                except (TypeError, ValueError):
                    logger.warning(f"Birdeye price invalid for {mint[:8]}: {value}")
                    self._record_birdeye_failure(mint)
                    return fallback
                
                if price <= 0:
                    logger.warning(f"Birdeye returned non-positive price {price} for {mint[:8]}")
                    self._record_birdeye_failure(mint)
                    return fallback
                
                self._clear_birdeye_failure(mint)
                return price
        
        except asyncio.TimeoutError:
            logger.warning(f"Birdeye price timeout for {mint[:8]}")
        except Exception as exc:
            logger.warning(f"Birdeye price error for {mint[:8]}: {exc}")
        
        self._record_birdeye_failure(mint)
        return fallback
    
    async def _fetch_pumpfun_curve_price(self, mint: str) -> Optional[float]:
        """
        Fetch price for Pump.fun bonding-curve tokens when no DEX price exists yet.
        """
        if not mint.endswith("pump"):
            return None
        
        cached = self._pumpfun_price_cache.get(mint)
        if cached:
            value, ts = cached
            if (datetime.now(timezone.utc) - ts) < self._pumpfun_cache_ttl:
                return value
        
        session = await self.get_session()
        url = f"{self.pumpfun_base_url}/{mint}"
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as exc:
            logger.debug("Pump.fun price fetch error for %s: %s", mint[:8], exc)
            return None
        
        usd_market_cap = float(data.get("usd_market_cap") or 0.0)
        if usd_market_cap <= 0:
            return None
        
        total_supply_raw = data.get("total_supply") or 0
        decimals = data.get("decimals") or self._pumpfun_decimals
        try:
            supply_tokens = total_supply_raw / (10 ** decimals)
        except Exception:
            supply_tokens = 0
        
        if not supply_tokens:
            return None
        
        price_usd = usd_market_cap / supply_tokens
        if price_usd <= 0:
            return None
        
        self._pumpfun_price_cache[mint] = (price_usd, datetime.now(timezone.utc))
        return price_usd
    
    async def _fetch_secondary_price(
        self,
        mint: str,
        session: Optional[aiohttp.ClientSession],
        fallback: Optional[float],
        token_data: Optional[Dict[str, Any]],
    ) -> Optional[float]:
        """
        Try secondary sources (Birdeye, Pump.fun) before falling back to stale prices.
        """
        price = await self._fetch_birdeye_price(mint, session, None)
        if price and price > 0:
            return price
        
        source = (token_data or {}).get("source", "")
        if source and source.lower() == "pumpfun" or mint.endswith("pump"):
            pump_price = await self._fetch_pumpfun_curve_price(mint)
            if pump_price and pump_price > 0:
                return pump_price
        
        return None
    
    async def _fetch_birdeye_metadata(
        self,
        mint: str,
        session: Optional[aiohttp.ClientSession],
        fallback: Optional[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        price = await self._fetch_birdeye_price(mint, session, None)
        if price and price > 0:
            metadata = {
                "price_usd": price,
                "liquidity_usd": float((fallback or {}).get("liquidity_usd", 0.0)),
                "volume_24h": float((fallback or {}).get("volume_24h", 0.0)),
                "volume_6h": float((fallback or {}).get("volume_6h", 0.0)),
                "volume_1h": float((fallback or {}).get("volume_1h", 0.0)),
                "price_change_24h": float((fallback or {}).get("price_change_24h", 0.0)),
                "price_change_6h": float((fallback or {}).get("price_change_6h", 0.0)),
                "price_change_1h": float((fallback or {}).get("price_change_1h", 0.0)),
                "dex_id": (fallback or {}).get("dex_id", "birdeye"),
                "pair_address": (fallback or {}).get("pair_address", ""),
                "chain_id": (fallback or {}).get("chain_id", self.birdeye_chain),
            }
            return metadata
        return fallback
    
    async def get_price(
        self,
        mint: str,
        fallback: Optional[float] = None,
        max_retries: int = 3,
        token_data: Optional[Dict[str, Any]] = None,
    ) -> Optional[float]:
        """Fetch price with retry logic - CRITICAL FIX"""
        
        session: Optional[aiohttp.ClientSession] = None
        
        for attempt in range(max_retries):
            try:
                session = await self.get_session()
                url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
                timeout = aiohttp.ClientTimeout(total=10)
                
                if self._should_skip_dexscreener():
                    logger.debug("Skipping DexScreener for %s due to active backoff", mint[:8])
                    secondary = await self._fetch_secondary_price(mint, session, fallback, token_data)
                    if secondary and secondary > 0:
                        return secondary
                    return fallback

                await self._throttle_dex_request()
                async with session.get(url, timeout=timeout) as resp:
                    # Check if request succeeded
                    if resp.status != 200:
                        if resp.status == 429:
                            retry_after = resp.headers.get("Retry-After")
                            try:
                                retry_seconds = max(int(float(retry_after)), 1) if retry_after else 10
                            except (TypeError, ValueError):
                                retry_seconds = 10
                            self._record_dex_backoff(retry_seconds)
                            secondary = await self._fetch_secondary_price(mint, session, fallback, token_data)
                            if secondary and secondary > 0:
                                return secondary
                            return fallback

                        logger.info(
                            "DexScreener status %s for %s - falling back to secondary sources",
                            resp.status,
                            mint[:8],
                        )
                        secondary = await self._fetch_secondary_price(mint, session, fallback, token_data)
                        if secondary and secondary > 0:
                            return secondary
                        return fallback
                    
                    # Parse JSON response
                    data = await resp.json()
                    pairs = data.get("pairs", [])
                    
                    # No pairs found for this token
                    if not pairs:
                        self._log_no_pairs(mint)
                        secondary = await self._fetch_secondary_price(mint, session, fallback, token_data)
                        if secondary and secondary > 0:
                            return secondary
                        return fallback
                    
                    # STEP 1: Filter for Raydium pairs on Solana
                    raydium_pairs = [
                        p for p in pairs
                        if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                    ]
                    
                    # STEP 2: If no Raydium pairs, use any Solana pairs
                    if not raydium_pairs:
                        raydium_pairs = [
                            p for p in pairs
                            if p.get("chainId") == "solana"
                        ]
                    
                    # STEP 3: Still nothing? Use any pair as last resort
                    if not raydium_pairs:
                        raydium_pairs = pairs
                    
                    # STEP 4: Sort by liquidity (most liquid = most accurate price)
                    raydium_pairs.sort(
                        key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                        reverse=True  # Highest liquidity first
                    )
                    
                    # STEP 5: Get price from most liquid pair
                    best_pair = raydium_pairs[0]
                    
                    # CRITICAL FIX: Parse priceUsd correctly
                    # API might return string or number, we handle both
                    price_raw = best_pair.get("priceUsd", 0)
                    
                    try:
                        # Convert to float (handles both string "0.00001" and number 0.00001)
                        price = float(price_raw)
                    except (ValueError, TypeError):
                        # If conversion fails, fall back
                        logger.error(f"Could not convert price '{price_raw}' to float for {mint[:8]}")
                        price = None
                    
                    # STEP 6: Sanity check
                    # Price should be positive and not absurdly high
                    if price is not None and price <= 0:
                        logger.warning(f"Got negative or zero price for {mint[:8]}")
                        price = None
                    
                    if price is not None and price > 1_000_000:
                        logger.warning(f"Got suspiciously high price {price} for {mint[:8]}")
                        price = None
                    
                    # SUCCESS! Return the price if valid
                    if price is not None:
                        self._dex_no_pair_logged.discard(mint)
                        return price
                    
                    secondary = await self._fetch_secondary_price(mint, session, fallback, token_data)
                    if secondary and secondary > 0:
                        return secondary
                    return fallback
            
            except asyncio.TimeoutError:
                logger.warning(f"Timeout on attempt {attempt+1}/{max_retries} for {mint[:8]}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    
            except Exception as e:
                logger.error(f"Error on attempt {attempt+1}/{max_retries} for {mint[:8]}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
        
        # Fallback to secondary sources if available
        secondary = await self._fetch_secondary_price(mint, session, fallback, token_data)
        if secondary and secondary > 0:
            logger.info("Using secondary price %.8f for %s", secondary, mint[:8])
            return secondary

        if fallback and fallback > 0:
            logger.info("Using token-provided fallback price %.8f for %s", fallback, mint[:8])
            return fallback

        logger.warning(f"Unable to obtain price for {mint[:8]} from any source")
        return None
    
    async def get_price_with_metadata(self, mint: str, fallback: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Fetch price AND additional metadata (liquidity, volume, etc)
        
        Args:
            mint: Token mint address
            
        Returns:
            Dictionary with price, liquidity, volume, etc or None
        """
        try:
            session = await self.get_session()
            url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
            timeout = aiohttp.ClientTimeout(total=10)
            
            if self._should_skip_dexscreener():
                logger.debug("Skipping DexScreener metadata for %s due to active backoff", mint[:8])
                return await self._fetch_birdeye_metadata(mint, session, fallback)

            await self._throttle_dex_request()
            async with session.get(url, timeout=timeout) as resp:
                if resp.status != 200:
                    if resp.status == 429:
                        retry_after = resp.headers.get("Retry-After")
                        try:
                            retry_seconds = max(int(float(retry_after)), 1) if retry_after else 10
                        except (TypeError, ValueError):
                            retry_seconds = 10
                        self._record_dex_backoff(retry_seconds)
                        return await self._fetch_birdeye_metadata(mint, session, fallback)

                    logger.info(
                        "DexScreener metadata status %s for %s - falling back to BirdEye",
                        resp.status,
                        mint[:8],
                    )
                    return await self._fetch_birdeye_metadata(mint, session, fallback)
                
                data = await resp.json()
                pairs = data.get("pairs", [])
                
                if not pairs:
                    self._log_no_pairs(mint)
                    return await self._fetch_birdeye_metadata(mint, session, fallback)
                
                # Filter and sort (same as get_price)
                raydium_pairs = [
                    p for p in pairs
                    if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                ]
                
                if not raydium_pairs:
                    raydium_pairs = [
                        p for p in pairs
                        if p.get("chainId") == "solana"
                    ]
                
                if not raydium_pairs:
                    raydium_pairs = pairs
                
                raydium_pairs.sort(
                    key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                    reverse=True
                )
                
                best_pair = raydium_pairs[0]
                
                # Extract all useful data
                price_raw = best_pair.get("priceUsd", 0)
                try:
                    price = float(price_raw)
                except (TypeError, ValueError):
                    logger.error(f"Could not convert metadata price '{price_raw}' for {mint[:8]}")
                    price = None

                if price is not None and price <= 0:
                    logger.warning(f"Metadata price is non-positive for {mint[:8]}")
                    price = None

                if price is not None and price > 1_000_000:
                    logger.warning(f"Metadata price suspiciously high {price} for {mint[:8]}")
                    price = None

                liquidity_data = best_pair.get("liquidity") or {}
                volume_data = best_pair.get("volume") or {}
                price_change = best_pair.get("priceChange") or {}

                if price is not None:
                    result = {
                        'price_usd': price,
                        'liquidity_usd': float(liquidity_data.get("usd", 0)),
                        'volume_24h': float(volume_data.get("h24", 0)),
                        'volume_6h': float(volume_data.get("h6", 0)),
                        'volume_1h': float(volume_data.get("h1", 0)),
                        'price_change_24h': float(price_change.get("h24", 0)),
                        'price_change_6h': float(price_change.get("h6", 0)),
                        'price_change_1h': float(price_change.get("h1", 0)),
                        'dex_id': best_pair.get("dexId", ""),
                        'pair_address': best_pair.get("pairAddress", ""),
                        'chain_id': best_pair.get("chainId", "")
                    }
                    self._dex_no_pair_logged.discard(mint)
                    return result

                return await self._fetch_birdeye_metadata(mint, session, fallback)
                
        except asyncio.TimeoutError:
            logger.warning(f"Timeout fetching metadata for {mint[:8]}")
        except Exception as e:
            logger.error(f"Error fetching metadata for {mint[:8]}: {e}")

        return await self._fetch_birdeye_metadata(mint, locals().get('session'), fallback)


# Create a global instance that can be reused
# REPLACE ME: If you want to use this in your code
_global_fetcher: Optional[PriceFetcher] = None


async def get_global_fetcher() -> PriceFetcher:
    """
    Get or create the global price fetcher instance
    
    Returns:
        Global PriceFetcher instance
    """
    global _global_fetcher
    if _global_fetcher is None:
        _global_fetcher = PriceFetcher()
    return _global_fetcher


async def get_price(mint: str, fallback: Optional[float] = None) -> Optional[float]:
    """
    Convenience function to fetch price
    
    Args:
        mint: Token mint address
        
    Returns:
        Current price or None
    """
    fetcher = await get_global_fetcher()
    return await fetcher.get_price(mint, fallback=fallback)


# Example usage
if __name__ == "__main__":
    import sys
    
    async def test():
        """Test the price fetcher"""
        
        # REPLACE ME: Add a token mint to test
        if len(sys.argv) > 1:
            test_mint = sys.argv[1]
        else:
            # Default: Test with USDC
            test_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        
        print(f"\n🔍 Testing price fetcher...")
        print(f"Token: {test_mint}")
        print()
        
        # Create fetcher
        fetcher = PriceFetcher()
        
        try:
            # Test simple price fetch
            print("Fetching price...")
            price = await fetcher.get_price(test_mint)
            
            if price:
                print(f"✅ Price: ${price:.8f}")
            else:
                print("❌ Could not fetch price")
            
            print()
            
            # Test metadata fetch
            print("Fetching full metadata...")
            metadata = await fetcher.get_price_with_metadata(test_mint)
            
            if metadata:
                print("✅ Metadata:")
                print(f"   Price: ${metadata['price_usd']:.8f}")
                print(f"   Liquidity: ${metadata['liquidity_usd']:,.2f}")
                print(f"   Volume 24h: ${metadata['volume_24h']:,.2f}")
                print(f"   Price change 24h: {metadata['price_change_24h']:+.2f}%")
                print(f"   DEX: {metadata['dex_id']}")
            else:
                print("❌ Could not fetch metadata")
            
        finally:
            # Always close the session
            await fetcher.close()
        
        print()
        print("✅ Test complete!")
    
    # Run test
    asyncio.run(test())

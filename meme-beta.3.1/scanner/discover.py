# scanner/discover.py
# DexScreener discover/trending integration
import aiohttp
from typing import Optional, List, Dict
import logging
from . import config as CFG

logger = logging.getLogger(__name__)


class DiscoverClient:
    """Client for DexScreener discover/trending feed"""

    BASE_URL = "https://io.dexscreener.com/u/trending/pairs/latest"

    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None

    async def get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=15)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session

    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()

    async def fetch_recent(self, limit: int) -> List[Dict]:
        """Fetch recent discover pairs from DexScreener"""
        session = await self.get_session()
        chain = CFG.DISCOVER_CHAIN
        url = f"{self.BASE_URL}/{chain}?limit={limit}"
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; DexDiscoverBot/1.0)",
            "Accept": "application/json, text/plain, */*",
            "Referer": f"https://dexscreener.com/{chain}",
            "Origin": "https://dexscreener.com",
            "Accept-Language": "en-US,en;q=0.9",
        }
        try:
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    logger.debug(
                        "Discover fetch failed: status %s for %s",
                        response.status,
                        url,
                    )
                    return []
                data = await response.json()
        except Exception as exc:
            logger.debug("Discover fetch exception: %s", exc)
            return []

        if isinstance(data, dict):
            pairs = data.get("pairs") or []
        else:
            pairs = data or []
        return pairs

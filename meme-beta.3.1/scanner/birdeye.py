# scanner/birdeye.py
# BirdEye REST API client (Solana)
import aiohttp
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class BirdEyeClient:
    """Minimal async client for BirdEye public REST API."""

    BASE_URL = "https://public-api.birdeye.so"

    def __init__(self, api_key: str, chain: str = "solana"):
        self.api_key = (api_key or "").strip()
        self.chain = chain
        self.session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if not self.api_key:
            raise RuntimeError("BirdEye API key is not configured")

        if self.session is None or self.session.closed:
            headers = {
                "accept": "application/json",
                "X-API-KEY": self.api_key,
                "x-chain": self.chain,
            }
            timeout = aiohttp.ClientTimeout(total=10)
            self.session = aiohttp.ClientSession(headers=headers, timeout=timeout)
        return self.session

    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()

    async def _request(self, path: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        try:
            session = await self._get_session()
        except RuntimeError as err:
            logger.debug("BirdEye client disabled: %s", err)
            return None

        url = f"{self.BASE_URL}{path}"
        try:
            async with session.get(url, params=params) as response:
                if response.status != 200:
                    text = await response.text()
                    logger.debug("BirdEye request failed (%s): %s %s", response.status, url, text)
                    return None
                data = await response.json()
        except Exception as exc:
            logger.debug("BirdEye request error %s: %s", url, exc)
            return None

        if isinstance(data, dict) and data.get("success", True):
            return data.get("data") or data

        logger.debug("BirdEye unexpected payload for %s: %s", url, data)
        return None

    async def get_token_market_data(self, address: str) -> Optional[Dict[str, Any]]:
        """Return price/liquidity/FDV/market cap for a Solana token mint."""
        if not address:
            return None
        return await self._request("/defi/v3/token/market-data", params={"address": address})

    async def get_price(self, address: str) -> Optional[float]:
        data = await self.get_token_market_data(address)
        if not data:
            return None
        price = data.get("price")
        try:
            return float(price)
        except (TypeError, ValueError):
            return None

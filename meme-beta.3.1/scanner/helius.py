# scanner/helius.py
# Helius client for blockchain data
import asyncio
import aiohttp
from datetime import datetime, timezone
from typing import List, Dict, Optional
from . import config as CFG

class HeliusClient:
    """Async Helius RPC client with rate limiting"""
    
    def __init__(self):
        self.semaphore = asyncio.Semaphore(CFG.MAX_CONCURRENT_DEXSCREENER)
        self.session: Optional[aiohttp.ClientSession] = None

    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _post_with_backoff(self, payload: dict, max_retries: int = 3) -> dict:
        """POST with exponential backoff on failures"""
        session = await self.get_session()
        async with self.semaphore:
            for attempt in range(max_retries):
                try:
                    async with session.post(CFG.HELIUS_ENDPOINT, json=payload) as response:
                        return await response.json()
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    await asyncio.sleep(2 ** attempt)
    
    async def get_recent_signatures(self, program_id: str, limit: int = 100) -> List[Dict]:
        """Get recent transaction signatures for a specific program"""
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getSignaturesForAddress",
            "params": [program_id, {"limit": limit}]
        }
        response = await self._post_with_backoff(payload)
        if not isinstance(response, dict):
            return []
        if "error" in response:
            raise RuntimeError(f"Helius error: {response['error']}")
        signatures = response.get("result")
        return signatures or []
    
    async def get_transaction(self, signature: str) -> Optional[Dict]:
        """Get transaction details"""
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getTransaction",
            "params": [
                signature,
                {
                    "maxSupportedTransactionVersion": 0,
                    "encoding": "jsonParsed"
                }
            ]
        }
        response = await self._post_with_backoff(payload)
        if not isinstance(response, dict):
            return None
        if "error" in response:
            raise RuntimeError(f"Helius error: {response['error']}")
        return response.get("result")


def extract_mints_from_tx(tx: Optional[Dict]) -> List[tuple]:
    """Extract all token mints from a transaction"""
    if not tx:
        return []
    
    mints = set()
    ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)
    
    # Get all mints from post token balances
    post_balances = tx.get("meta", {}).get("postTokenBalances") or []
    for balance in post_balances:
        mint = balance.get("mint")
        if mint:
            mints.add((mint, ts))
    
    return list(mints)

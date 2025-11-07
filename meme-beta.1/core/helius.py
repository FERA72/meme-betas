# core/helius.py
# Advanced Helius client with async support and rate limiting
import asyncio
import aiohttp
from datetime import datetime, timezone
from typing import List, Dict, Optional
from .config import HELIUS_RPC, RAYDIUM_AMM_V4, MAX_CONCURRENT_REQUESTS, BACKOFF_429_SECONDS

class HeliusClient:
    """Async Helius RPC client with rate limiting and circuit breaker"""
    
    def __init__(self):
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self.session: Optional[aiohttp.ClientSession] = None
        self.consecutive_429s = 0
        self.circuit_open = False
        
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _post_with_backoff(self, payload: dict, max_retries: int = 3) -> dict:
        """POST with exponential backoff on failures"""
        if self.circuit_open:
            await asyncio.sleep(BACKOFF_429_SECONDS)
            self.circuit_open = False
            self.consecutive_429s = 0
        
        async with self.semaphore:
            session = await self.get_session()
            
            for attempt in range(max_retries):
                try:
                    async with session.post(HELIUS_RPC, json=payload) as response:
                        if response.status == 429:
                            self.consecutive_429s += 1
                            if self.consecutive_429s >= 3:
                                self.circuit_open = True
                                print(f"[Helius] Circuit breaker opened after {self.consecutive_429s} 429s")
                            wait = (2 ** attempt) * 1.0
                            await asyncio.sleep(wait)
                            continue
                        
                        self.consecutive_429s = 0
                        response.raise_for_status()
                        data = await response.json()
                        return data.get("result")
                        
                except aiohttp.ClientError as e:
                    if attempt == max_retries - 1:
                        raise
                    await asyncio.sleep(2 ** attempt)
            
            return None
    
    async def get_recent_signatures(self, limit: int = 100) -> List[Dict]:
        """Get recent Raydium transaction signatures"""
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getSignaturesForAddress",
            "params": [RAYDIUM_AMM_V4, {"limit": limit}]
        }
        result = await self._post_with_backoff(payload)
        return result or []
    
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
        return await self._post_with_backoff(payload)
    
    async def get_transactions_batch(self, signatures: List[str]) -> List[Optional[Dict]]:
        """Get multiple transactions concurrently"""
        tasks = [self.get_transaction(sig) for sig in signatures]
        return await asyncio.gather(*tasks, return_exceptions=True)

def extract_mints_from_tx(tx: Optional[Dict]) -> List[tuple]:
    """
    Extract all token mints from a transaction.
    Returns list of (mint_address, timestamp) tuples.
    """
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

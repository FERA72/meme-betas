# scanner/utils.py
# Utility functions and classes
import asyncio
import time
import math
from collections import defaultdict
from typing import Dict, Tuple, Optional, Union
import logging

logger = logging.getLogger(__name__)

class TokenCache:
    """TTL cache to prevent duplicate token processing"""
    
    def __init__(self, ttl_seconds: int):
        self.cache: Dict[Tuple[str, str], Tuple[float, float]] = {}
        self.ttl = ttl_seconds
    
    def should_process(self, mint: str, pair: str, new_score: float, 
                      min_score_delta: float, min_cooldown: float) -> bool:
        """Determine if we should process this token"""
        key = (mint, pair)
        now = time.time()
        
        if key in self.cache:
            cached_time, cached_score = self.cache[key]
            
            # Check if cache expired (TTL)
            if now - cached_time > self.ttl:
                self.cache[key] = (now, new_score)
                return True
            
            # Check if score increased significantly
            score_delta = new_score - cached_score
            if score_delta >= min_score_delta:
                self.cache[key] = (now, new_score)
                logger.info(f"Score improved by {score_delta:.1f}, reposting")
                return True
            
            # Check if still in cooldown
            if now - cached_time < min_cooldown:
                return False
            
            return False
        
        # First time seeing this token
        self.cache[key] = (now, new_score)
        return True
    
    def cleanup(self):
        """Remove expired entries from cache"""
        now = time.time()
        self.cache = {
            k: v for k, v in self.cache.items() 
            if now - v[0] <= self.ttl
        }


class RateLimiter:
    """Semaphore-based rate limiter with exponential backoff"""
    
    def __init__(self, max_concurrent: int, backoff_base: float = 2):
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.backoff_base = backoff_base
        self.retry_count = defaultdict(int)
    
    async def execute(self, coro, key: str = "default", max_retries: int = 3):
        """Execute a coroutine with rate limiting and backoff"""
        async with self.semaphore:
            for attempt in range(max_retries):
                try:
                    result = await coro
                    self.retry_count[key] = 0
                    return result
                    
                except Exception as e:
                    error_str = str(e).lower()
                    
                    if "429" in error_str or "rate" in error_str:
                        if attempt < max_retries - 1:
                            backoff = self.backoff_base ** attempt
                            self.retry_count[key] += 1
                            logger.warning(f"Rate limited, backing off {backoff}s")
                            await asyncio.sleep(backoff)
                            continue
                        else:
                            raise
                    else:
                        raise


def logistic(x: float, mid: float, k: float) -> float:
    """Logistic/sigmoid function for smooth saturation curves"""
    try:
        return 1.0 / (1.0 + math.exp(-k * (x - mid)))
    except OverflowError:
        return 0.0 if x < mid else 1.0


def clamp01(x: float) -> float:
    """Clamp value between 0 and 1"""
    return max(0.0, min(1.0, x))


def safe_divide(a: float, b: float, default: float = 0.0) -> float:
    """Safe division that returns default on divide-by-zero"""
    return a / b if b != 0 else default


def safe_float(value: Union[str, float, int, None], default: float = 0.0) -> float:
    """Safely convert arbitrary input to float"""
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value: Union[str, float, int, None], default: int = 0) -> int:
    """Safely convert arbitrary input to int"""
    try:
        if value is None or value == "":
            return default
        return int(value)
    except (TypeError, ValueError):
        return default

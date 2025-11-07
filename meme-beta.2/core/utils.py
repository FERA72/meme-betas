# core/utils.py
# ===============================================================================
# UTILITY CLASSES - Token Cache & Rate Limiter
# NEW in Beta 2.0: Professional-grade utilities
# ===============================================================================
import asyncio
import time
import math
from collections import defaultdict
from typing import Dict, Tuple, Optional
import logging

logger = logging.getLogger(__name__)

# ==================== TOKEN CACHE ====================

class TokenCache:
    """
    TTL cache to prevent duplicate token processing.
    
    Tracks (mint, pair) combinations with timestamps and scores.
    Implements smart reposting logic:
    - Cache expiration (TTL)
    - Score improvement threshold
    - Minimum cooldown period
    """
    
    def __init__(self, ttl_seconds: int):
        """
        Initialize cache
        
        Args:
            ttl_seconds: Time-to-live for cache entries in seconds
        """
        self.cache: Dict[Tuple[str, str], Tuple[float, float]] = {}  # (mint, pair) -> (timestamp, last_score)
        self.ttl = ttl_seconds
    
    def should_process(self, mint: str, pair: str, new_score: float, 
                      min_score_delta: float, min_cooldown: float) -> bool:
        """
        Determine if we should process this token.
        
        Logic:
        1. If cache expired → YES
        2. If score increased by min_score_delta → YES  
        3. If still in cooldown period → NO
        4. Otherwise → NO
        
        Args:
            mint: Token mint address
            pair: Pair address
            new_score: New calculated score
            min_score_delta: Minimum score increase to repost
            min_cooldown: Minimum seconds between reposts
            
        Returns:
            True if should process, False if should skip
        """
        key = (mint, pair)
        now = time.time()
        
        if key in self.cache:
            cached_time, cached_score = self.cache[key]
            
            # Check if cache expired (TTL)
            if now - cached_time > self.ttl:
                self.cache[key] = (now, new_score)
                logger.debug(f"Cache expired for {mint[:8]}, processing")
                return True
            
            # Check if score increased significantly
            score_delta = new_score - cached_score
            if score_delta >= min_score_delta:
                self.cache[key] = (now, new_score)
                logger.info(f"Score improved by {score_delta:.1f} for {mint[:8]}, reposting")
                return True
            
            # Check if still in cooldown
            if now - cached_time < min_cooldown:
                logger.debug(f"In cooldown for {mint[:8]} (score delta: {score_delta:.1f})")
                return False
            
            # Cache valid, no significant improvement
            logger.debug(f"Skipping {mint[:8]}, score only improved by {score_delta:.1f}")
            return False
        
        # First time seeing this token
        self.cache[key] = (now, new_score)
        logger.debug(f"New token {mint[:8]}, processing")
        return True
    
    def cleanup(self):
        """Remove expired entries from cache"""
        now = time.time()
        before_count = len(self.cache)
        self.cache = {
            k: v for k, v in self.cache.items() 
            if now - v[0] <= self.ttl
        }
        removed = before_count - len(self.cache)
        if removed > 0:
            logger.info(f"Cache cleanup: removed {removed} expired entries")


# ==================== RATE LIMITER ====================

class RateLimiter:
    """
    Semaphore-based rate limiter with exponential backoff.
    
    Prevents overwhelming APIs with too many concurrent requests.
    Implements exponential backoff on rate limit errors (429).
    """
    
    def __init__(self, max_concurrent: int, backoff_base: float = 2):
        """
        Initialize rate limiter
        
        Args:
            max_concurrent: Maximum number of concurrent operations
            backoff_base: Base for exponential backoff (default: 2)
        """
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.backoff_base = backoff_base
        self.retry_count = defaultdict(int)  # Track retries per key
    
    async def execute(self, coro, key: str = "default", max_retries: int = 3):
        """
        Execute a coroutine with rate limiting and backoff.
        
        Args:
            coro: Coroutine to execute
            key: Unique key for retry tracking
            max_retries: Maximum number of retry attempts
            
        Returns:
            Result of coroutine
            
        Raises:
            Exception: If max retries exceeded or non-retryable error
        """
        async with self.semaphore:
            for attempt in range(max_retries):
                try:
                    result = await coro
                    self.retry_count[key] = 0  # Reset on success
                    return result
                    
                except Exception as e:
                    error_str = str(e).lower()
                    
                    # Check if it's a rate limit error
                    if "429" in error_str or "rate" in error_str or "limit" in error_str:
                        if attempt < max_retries - 1:
                            # Calculate exponential backoff
                            backoff = self.backoff_base ** attempt
                            self.retry_count[key] += 1
                            
                            logger.warning(
                                f"Rate limited on {key} (attempt {attempt + 1}/{max_retries}), "
                                f"backing off {backoff}s"
                            )
                            
                            await asyncio.sleep(backoff)
                            continue
                        else:
                            logger.error(f"Max retries exceeded for {key}")
                            raise
                    else:
                        # Non-retryable error
                        logger.error(f"Non-retryable error for {key}: {e}")
                        raise


# ==================== UTILITY FUNCTIONS ====================

def logistic(x: float, mid: float, k: float) -> float:
    """
    Logistic/sigmoid function for smooth saturation curves.
    
    Prevents linear scoring cliffs and over-rewarding outliers.
    Used in scoring to create smooth transitions instead of hard thresholds.
    
    Args:
        x: Input value
        mid: Midpoint (inflection point of curve)
        k: Steepness parameter (higher = steeper)
        
    Returns:
        Value between 0 and 1
        
    Example:
        >>> logistic(25000, mid=25000, k=0.00015)
        0.5  # At midpoint
        >>> logistic(50000, mid=25000, k=0.00015)
        0.73  # Above midpoint
    """
    try:
        return 1.0 / (1.0 + math.exp(-k * (x - mid)))
    except OverflowError:
        # Handle extreme values
        return 0.0 if x < mid else 1.0


def clamp01(x: float) -> float:
    """
    Clamp value between 0 and 1.
    
    Args:
        x: Input value
        
    Returns:
        Value clamped to [0, 1] range
    """
    return max(0.0, min(1.0, x))


def safe_divide(a: float, b: float, default: float = 0.0) -> float:
    """
    Safe division that returns default on divide-by-zero.
    
    Args:
        a: Numerator
        b: Denominator
        default: Value to return if b is 0
        
    Returns:
        a/b or default if b is 0
    """
    return a / b if b != 0 else default


def format_number(num: float) -> str:
    """
    Format large numbers with K/M/B suffixes.
    
    Args:
        num: Number to format
        
    Returns:
        Formatted string (e.g., "$1.5M", "$500K")
    """
    if num >= 1_000_000_000:
        return f"${num/1_000_000_000:.2f}B"
    elif num >= 1_000_000:
        return f"${num/1_000_000:.2f}M"
    elif num >= 1_000:
        return f"${num/1_000:.2f}K"
    else:
        return f"${num:.2f}"


def format_percentage(value: float) -> str:
    """
    Format percentage with color coding.
    
    Args:
        value: Percentage value (positive or negative)
        
    Returns:
        Formatted string with + or - prefix
    """
    if value > 0:
        return f"+{value:.1f}%"
    else:
        return f"{value:.1f}%"

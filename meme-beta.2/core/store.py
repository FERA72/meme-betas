# core/store.py
# Simple in-memory storage (can be upgraded to SQLite later)
from typing import Set
import time

# In-memory caches
_seen_signatures: Set[str] = set()
_posted_mints: dict = {}  # mint -> (timestamp, last_score)

def is_signature_seen(signature: str) -> bool:
    """Check if signature was already processed"""
    return signature in _seen_signatures

def mark_signature_seen(signature: str):
    """Mark signature as processed"""
    _seen_signatures.add(signature)

def should_repost(mint: str, new_score: float, min_delta: float, cooldown_sec: float) -> tuple:
    """
    Check if we should repost this mint.
    
    Returns: (should_post, last_score)
    """
    if mint not in _posted_mints:
        return True, 0.0
    
    last_time, last_score = _posted_mints[mint]
    now = time.time()
    
    # Check cooldown
    if now - last_time < cooldown_sec:
        # In cooldown, check if score improved enough
        if new_score - last_score >= min_delta:
            return True, last_score
        return False, last_score
    
    # Cooldown passed
    return True, last_score

def mark_posted(mint: str, score: float):
    """Mark mint as posted"""
    _posted_mints[mint] = (time.time(), score)

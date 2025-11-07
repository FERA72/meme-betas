# core/helius.py
# Module for interacting with Helius RPC API
import os
import requests
from requests.adapters import HTTPAdapter, Retry
from datetime import datetime, timezone
from .config import HELIUS_RPC, RAYDIUM_AMM_V4

# Default timeout for Helius requests
DEFAULT_TIMEOUT = float(os.getenv("HELIUS_TIMEOUT", "45"))

# Create a session with retries and backoff for reliability
_session = requests.Session()
retries = Retry(
    total=5,                      # Max 5 retries
    connect=3,                    # 3 connection retries
    read=3,                       # 3 read retries
    backoff_factor=0.5,          # Wait 0.5, 1.0, 2.0 seconds between retries
    status_forcelist=[429, 500, 502, 503, 504],  # Retry on these HTTP codes
    allowed_methods=frozenset(["POST"]),
)
_adapter = HTTPAdapter(max_retries=retries, pool_connections=10, pool_maxsize=10)
_session.mount("https://", _adapter)

def _post(payload):
    """Internal helper to POST to Helius RPC"""
    r = _session.post(HELIUS_RPC, json=payload, timeout=DEFAULT_TIMEOUT)
    r.raise_for_status()
    return r.json()["result"]

def get_recent_signatures(limit=25):
    """
    Get recent transaction signatures for the Raydium AMM program.
    These are the latest pool creations/interactions on Raydium.
    """
    return _post({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getSignaturesForAddress",
        "params": [RAYDIUM_AMM_V4, {"limit": limit}]
    })

def get_tx(signature):
    """
    Get full transaction details for a given signature.
    Returns parsed transaction data including token balances.
    """
    return _post({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTransaction",
        "params": [signature, {"maxSupportedTransactionVersion": 0, "encoding": "jsonParsed"}]
    })

def extract_new_mints(tx):
    """
    Extract newly created token mints from a transaction.
    Looks for mints that appear in postTokenBalances but not in preTokenBalances.
    Returns list of (mint_address, timestamp) tuples.
    """
    out = []
    if not tx:
        return out
    
    # Get transaction timestamp
    ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)
    
    # Get token balances before and after transaction
    post = tx.get("meta", {}).get("postTokenBalances") or []
    pre = {b.get("mint") for b in (tx.get("meta", {}).get("preTokenBalances") or [])}
    
    # Find mints that only exist after the transaction (new tokens)
    for b in post:
        mint = b.get("mint")
        if mint and mint not in pre:
            out.append((mint, ts))
    
    return out

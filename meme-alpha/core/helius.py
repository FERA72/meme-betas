# core/helius.py - Get NEWEST signatures first
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime, timezone
from .config import HELIUS_RPC, RAYDIUM_AMM_V4

DEFAULT_TIMEOUT = 45

# Session with retries
_session = requests.Session()
retries = Retry(
    total=5, connect=3, read=3,
    backoff_factor=0.5,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=frozenset(["POST"]),
)
_adapter = HTTPAdapter(max_retries=retries, pool_connections=10, pool_maxsize=10)
_session.mount("https://", _adapter)


def _post(payload):
    """Execute Helius RPC call"""
    r = _session.post(HELIUS_RPC, json=payload, timeout=DEFAULT_TIMEOUT)
    r.raise_for_status()
    result = r.json()
    
    if "error" in result:
        raise RuntimeError(f"Helius error: {result['error']}")
    
    return result.get("result")


def get_recent_signatures(limit=60):
    """
    Get NEWEST signatures from Raydium AMM V4 program
    These are already sorted newest-first by Solana RPC
    """
    result = _post({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getSignaturesForAddress",
        "params": [
            RAYDIUM_AMM_V4,
            {
                "limit": limit
                # No 'before' param = get newest signatures
            }
        ]
    })
    
    if result:
        # Signatures are returned newest-first
        print(f"[HELIUS] Signatures are sorted by slot (newest first)")
        # Show first signature's slot for debugging
        if result:
            first_slot = result[0].get("slot", "unknown")
            last_slot = result[-1].get("slot", "unknown") if len(result) > 1 else "unknown"
            print(f"[HELIUS] Slot range: {first_slot} (newest) -> {last_slot} (oldest)")
    
    return result or []


def get_tx(signature):
    """Get full transaction details"""
    return _post({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTransaction",
        "params": [signature, {
            "maxSupportedTransactionVersion": 0,
            "encoding": "jsonParsed"
        }]
    })


def mints_from_tx(tx):
    """
    Extract ALL SPL mint addresses from transaction
    (from postTokenBalances)
    """
    out = set()
    if not tx:
        return out
    
    post = tx.get("meta", {}).get("postTokenBalances") or []
    for b in post:
        mint = b.get("mint")
        if mint:
            out.add(mint)
    
    return out

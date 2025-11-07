# core/market.py
# Module for fetching market data from DexScreener API
import requests
from datetime import datetime, timezone

# DexScreener API endpoint for token data
DEX_TOKEN = "https://api.dexscreener.com/latest/dex/tokens/{mint}"

def _to_float(v) -> float:
    """Safely convert value to float, return 0.0 if invalid"""
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

def _liq_usd(p) -> float:
    """Extract liquidity USD from a pair dict"""
    return _to_float((p.get("liquidity") or {}).get("usd"))

def fetch_market(mint: str):
    """
    Fetch market data for a token mint from DexScreener.
    Returns dict with:
      - liq_usd: liquidity in USD
      - mcap_usd: market cap / FDV in USD
      - symbol: token symbol
      - mint: token mint address
      - pair_address: pair contract address (for Axiom)
      - pair_url: DexScreener URL for the pair
      - age_min: age of the pair in minutes
    Returns None if no data found.
    """
    r = requests.get(DEX_TOKEN.format(mint=mint), timeout=20)
    r.raise_for_status()
    
    data = r.json()
    pairs = data.get("pairs") or []
    
    if not pairs:
        return None
    
    # Sort by liquidity and take the most liquid pair
    pairs.sort(key=_liq_usd, reverse=True)
    p = pairs[0]
    
    # Extract market data
    liq = _liq_usd(p)
    mc = _to_float(p.get("fdv") or p.get("marketCap"))
    base = p.get("baseToken") or {}
    symbol = base.get("symbol") or "UNKNOWN"
    mint_addr = base.get("address") or mint
    url = p.get("url")
    
    # IMPORTANT: Get pair address for Axiom (not mint address!)
    pair_addr = p.get("pairAddress")
    
    # Calculate age from pair creation time
    age_min = None
    created_ms = p.get("pairCreatedAt")
    if created_ms:
        ts = datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
        age_min = (datetime.now(timezone.utc) - ts).total_seconds() / 60.0
    
    return {
        "liq_usd": liq,
        "mcap_usd": mc,
        "symbol": symbol,
        "mint": mint_addr,
        "pair_address": pair_addr,  # For Axiom link
        "pair_url": url,
        "age_min": age_min
    }

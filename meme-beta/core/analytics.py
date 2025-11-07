# core/analytics.py
# Analytics module for tracking signals and outcomes
import time
import json
import requests
from datetime import datetime, timezone
from .market import DEX_TOKEN, _liq_usd, _to_float
from . import store

def _age_min(created_ms):
    """Calculate age in minutes from creation timestamp"""
    if not created_ms:
        return None
    ts = datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
    return (datetime.now(timezone.utc) - ts).total_seconds() / 60.0

def _get_pair_for_mint(mint: str):
    """Get the most liquid pair for a mint from DexScreener"""
    r = requests.get(DEX_TOKEN.format(mint=mint), timeout=20)
    r.raise_for_status()
    pairs = (r.json().get("pairs") or [])
    if not pairs:
        return None
    pairs.sort(key=_liq_usd, reverse=True)
    return pairs[0]

def snapshot_for_mint(mint: str):
    """
    Get a comprehensive snapshot of market data for a mint.
    Includes price, liquidity, volume, transaction counts, etc.
    Returns None if no data available.
    """
    p = _get_pair_for_mint(mint)
    if not p:
        return None
    
    base = p.get("baseToken") or {}
    txns = p.get("txns") or {}
    vol = p.get("volume") or {}
    
    return {
        "mint": base.get("address") or mint,
        "symbol": base.get("symbol") or "UNKNOWN",
        "pair_url": p.get("url"),
        "price_usd": _to_float(p.get("priceUsd")),
        "liq_usd": _liq_usd(p),
        "fdv_usd": _to_float(p.get("fdv") or p.get("marketCap")),
        "age_min": _age_min(p.get("pairCreatedAt")),
        # Transaction counts across different timeframes
        "tx_m5_buys": int((txns.get("m5") or {}).get("buys") or 0),
        "tx_m5_sells": int((txns.get("m5") or {}).get("sells") or 0),
        "tx_m15_buys": int((txns.get("m15") or {}).get("buys") or 0),
        "tx_m15_sells": int((txns.get("m15") or {}).get("sells") or 0),
        "tx_h1_buys": int((txns.get("h1") or {}).get("buys") or 0),
        "tx_h1_sells": int((txns.get("h1") or {}).get("sells") or 0),
        # Volume across different timeframes
        "vol_m5_usd": _to_float((vol.get("m5") or 0)),
        "vol_m15_usd": _to_float((vol.get("m15") or 0)),
        "vol_h1_usd": _to_float((vol.get("h1") or 0)),
    }

def record_signal(mk: dict, score: float, parts: dict):
    """
    Record a signal with full market snapshot to database.
    Returns the signal ID.
    """
    snap = snapshot_for_mint(mk["mint"])
    if not snap:
        return None
    
    # Add score information to snapshot
    snap.update({
        "score": score,
        "score_parts": json.dumps(parts),
        "ts": int(time.time()),
    })
    
    return store.insert_signal(snap)

def update_outcome_for_signal(signal_id: int, mint: str, t0_price: float, horizon: str):
    """
    Update outcome for a specific signal at a given time horizon.
    Calculates return percentage based on price change.
    """
    snap = snapshot_for_mint(mint)
    if not snap:
        return
    
    price_now = snap["price_usd"] or 0.0
    
    # Calculate return percentage
    ret = 0.0 if not t0_price else ((price_now - t0_price) / t0_price) * 100.0
    
    store.upsert_outcome(signal_id, horizon, t0_price, price_now, ret)

def update_recent_outcomes(hours_back: int = 6):
    """
    Batch update outcomes for recent signals.
    Checks 5m, 15m, and 60m time horizons for paper trading results.
    """
    rows = store.recent_signals(hours_back)
    
    for sig in rows:
        sid = sig["id"]
        mint = sig["mint"]
        p0 = sig["price_usd"]
        ts = sig["ts"]
        
        # Update outcomes for different time horizons
        for h in ("5m", "15m", "60m"):
            store.ensure_outcome_row(sid, h, p0)
            update_outcome_for_signal(sid, mint, p0, h)

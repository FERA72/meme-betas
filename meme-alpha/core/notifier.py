# core/notifier.py - Post rich Discord notifications for new coins
import json
import requests
from .config import DISCORD_WEBHOOK, DRY_RUN, HELIUS_RPC


def _valid_url(u: str) -> bool:
    return isinstance(u, str) and u.startswith(("http://", "https://")) and len(u) < 2000


def _format_number(n) -> str:
    try:
        val = float(n or 0)
        if val >= 1_000_000:
            return f"${val/1_000_000:.2f}M"
        elif val >= 1_000:
            return f"${val/1_000:.1f}K"
        else:
            return f"${val:.0f}"
    except Exception:
        return "n/a"


def get_token_metadata(mint: str):
    """Fetch token metadata from Helius DAS to resolve name/icon."""
    try:
        payload = {
            "jsonrpc": "2.0",
            "id": "metadata-request",
            "method": "getAsset",
            "params": {"id": mint, "displayOptions": {"showFungible": True}},
        }
        r = requests.post(HELIUS_RPC, json=payload, timeout=10)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            return None

        result = data.get("result", {})
        content = result.get("content", {})
        metadata = content.get("metadata", {})

        name = metadata.get("name") or ""
        symbol = metadata.get("symbol", "")

        icon_url = None
        json_uri = content.get("json_uri")
        if json_uri and _valid_url(json_uri):
            try:
                meta_response = requests.get(json_uri, timeout=5)
                meta_json = meta_response.json()
                icon_url = meta_json.get("image") or meta_json.get("icon")
            except Exception:
                pass
        if not icon_url:
            icon_url = (content.get("links", {}) or {}).get("image")

        return {
            "name": (name or symbol or "Unknown Token").strip(),
            "symbol": symbol,
            "icon_url": icon_url if _valid_url(icon_url) else None,
        }
    except Exception as e:
        print(f"[NOTIFIER] Could not fetch metadata for {mint}: {repr(e)}")
        return None


def post(market: dict, score: float, parts: dict):
    sym = (market.get("symbol") or "UNKNOWN")[:256]
    mint = (market.get("mint") or "").strip()
    pair_url = market.get("pair_url") or market.get("url") or ""
    if not _valid_url(pair_url):
        pair_url = None

    meta = get_token_metadata(mint) if mint else None
    token_name = meta.get("name") if meta else sym
    token_icon = meta.get("icon_url") if meta else None

    # Description
    desc_parts = [
        f"Score: {float(score):.1f}/100",
    ]
    if pair_url:
        desc_parts.append(f"DexScreener: {pair_url}")
    description = "\n".join(desc_parts)

    # Metrics
    txns = market.get("txns", {})
    vol = market.get("volume", {})
    buys_5m = (txns.get("m5") or {}).get("buys") or 0
    sells_5m = (txns.get("m5") or {}).get("sells") or 0
    buys_1h = (txns.get("h1") or {}).get("buys") or 0
    sells_1h = (txns.get("h1") or {}).get("sells") or 0
    vol_5m = (vol or {}).get("m5") or 0
    vol_1h = (vol or {}).get("h1") or 0

    fields = [
        {"name": "Market Cap", "value": _format_number(market.get("mcap_usd")), "inline": True},
        {"name": "Liquidity", "value": _format_number(market.get("liq_usd")), "inline": True},
        {"name": "Age", "value": f"{float(market.get('age_min') or 0):.1f}m", "inline": True},
        {"name": "Buys (5m/1h)", "value": f"{buys_5m} / {buys_1h}", "inline": True},
        {"name": "Sells (5m/1h)", "value": f"{sells_5m} / {sells_1h}", "inline": True},
        {"name": "Volume (5m/1h)", "value": f"{_format_number(vol_5m)} / {_format_number(vol_1h)}", "inline": True},
        {"name": "Contract Address", "value": f"`{mint}`" if mint else "n/a", "inline": False},
    ]

    embed = {
        "title": f"{token_name}",
        "description": description,
        "color": 0x00FF88,
        "fields": fields,
        "footer": {"text": f"Symbol: {sym} | FDV/Liq Score: {float(parts.get('ratio') or 0):.1f}"},
    }
    if token_icon:
        embed["thumbnail"] = {"url": token_icon}

    payload = {"content": "", "embeds": [embed], "allowed_mentions": {"parse": []}}

    if DRY_RUN or not DISCORD_WEBHOOK:
        print("[DRY] Discord payload:", json.dumps(payload, indent=2)[:1500])
        return

    try:
        r = requests.post(DISCORD_WEBHOOK, json=payload, timeout=20)
        r.raise_for_status()
        print(f"[NOTIFIER] Posted {sym} to Discord")
    except Exception as e:
        print(f"[NOTIFIER] Error posting to Discord: {repr(e)}")
        try:
            simple = {
                "content": (
                    f"New Token Alert: {token_name}\n"
                    f"Symbol: {sym} | Score: {float(score):.1f}/100\n"
                    f"Market Cap: {_format_number(market.get('mcap_usd'))} | "
                    f"Liquidity: {_format_number(market.get('liq_usd'))}\n"
                    f"Contract: `{mint}`"
                ),
                "allowed_mentions": {"parse": []},
            }
            r2 = requests.post(DISCORD_WEBHOOK, json=simple, timeout=20)
            r2.raise_for_status()
            print(f"[NOTIFIER] Posted {sym} to Discord (fallback mode)")
        except Exception as e2:
            print(f"[NOTIFIER] Fallback also failed: {repr(e2)}")

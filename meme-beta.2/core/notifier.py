# core/notifier.py
# Professional Discord webhook notifier with Axiom + DexScreener links
import aiohttp
from typing import Dict, List
from core import config as CFG
from core.utils import format_number
import logging

logger = logging.getLogger(__name__)

async def post_signal(features: dict, score: float, breakdown: dict, regime: str, 
                     risk_flags: List[str], risk_score: str, is_winner: bool = False,
                     winner_signals: List[str] = None):
    """
    Post enhanced signal to Discord with all metrics.
    
    NEW in Beta 2.0: Much richer embeds with winner badges!
    """
    if CFG.DRY_RUN:
        logger.info(f"[DRY RUN] Would post {features['symbol']} score={score} regime={regime}")
        return
    
    # Determine color
    if is_winner:
        color = CFG.DISCORD_COLOR_WINNER
    elif regime == "FRESH":
        color = CFG.DISCORD_COLOR_FRESH
    else:
        color = CFG.DISCORD_COLOR_YOUNG
    
    # Build title with badges
    title = f"{'🏆 WINNER ' if is_winner else ''}{features['symbol']} • {regime} • Score: {score:.1f}"
    
    # Build description
    age_str = f"{features['age_min']:.1f}m" if features['age_min'] else "Unknown"
    desc_parts = [
        f"**Age:** {age_str}",
        f"**Liquidity:** {format_number(features['liq_usd'])}",
        f"**Vol Pulse:** {features['vol_pulse_15m']:.2f}x",
        f"**Buy/Sell:** {features['buy_sell_ratio_tx']:.2f}x",
    ]
    
    if is_winner and winner_signals:
        desc_parts.append(f"\n**Winner Signals:**")
        for sig in winner_signals:
            desc_parts.append(f"• {sig}")
    
    description = "\n".join(desc_parts)
    
    # Build fields
    fields = [
        {
            "name": "💰 Liquidity & Market",
            "value": f"Liq: {format_number(features['liq_usd'])}\nFDV: {format_number(features['fdv'])}\nFDV/Liq: {features['fdv_to_liq']:.1f}",
            "inline": True
        },
        {
            "name": "📊 Volume",
            "value": f"15m: {format_number(features['vol_15m_usd'])}\n24h: {format_number(features['vol_24h_usd'])}\nPulse: {features['vol_pulse_15m']:.2f}x",
            "inline": True
        },
        {
            "name": "🔥 Activity",
            "value": f"Buys: {features['buys_5m'] + features['buys_1h']}\nSells: {features['sells_5m'] + features['sells_1h']}\nRatio: {features['buy_sell_ratio_tx']:.2f}x",
            "inline": True
        },
        {
            "name": "📈 Score Breakdown",
            "value": "\n".join([f"{k}: {v}" for k, v in breakdown.items()]),
            "inline": False
        }
    ]
    
    # Add risk flags if any
    if risk_flags:
        risk_text = "\n".join(risk_flags)
        fields.append({
            "name": f"⚠️  Risk Level: {risk_score}",
            "value": risk_text,
            "inline": False
        })
    
    # Add Quick Links field (Axiom + DexScreener)
    pair_address = features.get("pair_address")
    mint = features.get("mint")
    
    # Build Axiom link
    if pair_address:
        axiom_link = f"https://axiom.trade/meme/{pair_address}"
    else:
        axiom_link = f"https://axiom.trade/meme/{mint}"
    
    # Build DexScreener link
    dexscreener_link = features.get("pair_url", f"https://dexscreener.com/solana/{pair_address or mint}")
    
    fields.append({
        "name": "🔗 Quick Links",
        "value": f"[📊 Axiom]({axiom_link}) • [🦎 DexScreener]({dexscreener_link})",
        "inline": False
    })
    
    embed = {
        "title": title,
        "description": description,
        "color": color,
        "fields": fields,
        "footer": {
            "text": f"Mint: {mint[:8]}... • Beta 2.0"
        },
        "timestamp": None
    }
    
    payload = {
        "embeds": [embed]
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(CFG.DISCORD_WEBHOOK_URL, json=payload) as resp:
                if resp.status != 204:
                    logger.error(f"Discord webhook failed: {resp.status}")
                else:
                    logger.info(f"Posted {features['symbol']} to Discord!")
    except Exception as e:
        logger.error(f"Failed to post to Discord: {e}")

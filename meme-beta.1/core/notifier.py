# core/notifier.py
# Enhanced Discord notifications with risk flags and regime info
import json
import requests
from datetime import datetime
from typing import Dict, List
from .config import DISCORD_WEBHOOK, DRY_RUN
from .scoring import calculate_volpulse, calculate_buysell_ratio

def post_signal(
    features: Dict,
    score: float,
    breakdown: Dict,
    regime: str,
    risk_flags: List[str],
    risk_score: int
):
    """
    Post enhanced signal to Discord with regime info and risk flags.
    """
    # Determine color based on score and risk
    if risk_score > 50:
        color = 0xff0000  # Red - High risk
    elif score >= 70:
        color = 0x00ff00  # Green - Excellent
    elif score >= 60:
        color = 0xffd700  # Gold - Very good
    elif score >= 50:
        color = 0xff8c00  # Orange - Good
    else:
        color = 0xffa500  # Light orange - Passed but caution
    
    # Format age
    age_min = features.get("age_min")
    if age_min is None:
        age_text = "Just Born! 🐣"
    elif age_min < 1:
        age_text = f"{int(age_min * 60)}s old"
    elif age_min < 60:
        age_text = f"{age_min:.1f}m old"
    else:
        age_text = f"{age_min/60:.1f}h old"
    
    # Calculate key metrics for display
    volpulse = calculate_volpulse(features)
    buysell = calculate_buysell_ratio(features)
    
    # Build links
    pair_address = features.get("pair_address")
    if pair_address:
        axiom_link = f"https://axiom.trade/meme/{pair_address}"
    else:
        axiom_link = f"https://axiom.trade/meme/{features['mint']}"
    
    pair_url = features.get("pair_url", axiom_link)
    
    # Build regime emoji
    regime_emoji = "🔥" if regime == "FRESH" else "⭐" if regime == "YOUNG" else "💫"
    
    # Build risk flags display
    risk_display = ""
    if risk_flags:
        risk_items = []
        for flag in risk_flags:
            if "MINT_AUTH" in flag:
                risk_items.append("🔴 Mint Auth")
            elif "FREEZE_AUTH" in flag:
                risk_items.append("🔴 Freeze Auth")
            elif "DEPLOYER" in flag:
                risk_items.append("⚠️ Deployer Sell")
            elif "TOP5" in flag:
                risk_items.append("⚠️ Whale Risk")
            elif "FDV_LIQ" in flag:
                risk_items.append("⚠️ High FDV/Liq")
            elif "LP_UNLOCKED" in flag:
                risk_items.append("⚠️ LP Unlocked")
            elif "LP_LOCKED" in flag:
                risk_items.append("✅ LP Locked")
            elif "LP_BURNED" in flag:
                risk_items.append("✅ LP Burned")
        risk_display = " | ".join(risk_items) if risk_items else "✅ No Major Flags"
    else:
        risk_display = "✅ No Major Flags"
    
    # Build score breakdown based on regime
    if regime == "FRESH":
        score_text = f"```\nVolPulse:  {breakdown.get('volpulse', 0)}/35\nLiquidity: {breakdown.get('liq', 0)}/25\nBuy/Sell:  {breakdown.get('buysell', 0)}/20\nSafety:    {breakdown.get('safety', 0)}/10\nHolders:   {breakdown.get('holders', 0)}/10\n```"
    else:  # YOUNG
        score_text = f"```\nVol/Liq:   {breakdown.get('vol_liq', 0)}/30\nLiquidity: {breakdown.get('liq', 0)}/25\nBuy/Sell:  {breakdown.get('buysell', 0)}/15\nHolders:   {breakdown.get('holders', 0)}/15\nSafety:    {breakdown.get('safety', 0)}/15\n```"
    
    # Get transaction counts
    buys = features.get("buys_m15", 0)
    sells = features.get("sells_m15", 0)
    
    # Build embed
    embed = {
        "title": f"🚀 {features['symbol']}",
        "url": axiom_link,
        "description": f"**Score: {score}/100** {regime_emoji} **{regime}**\n\n",
        "color": color,
        "fields": [
            {
                "name": "⏰ Age",
                "value": age_text,
                "inline": True
            },
            {
                "name": "💰 Liquidity",
                "value": f"${int(features['liq_usd']):,}",
                "inline": True
            },
            {
                "name": "📊 Market Cap",
                "value": f"${int(features['mcap_usd']):,}" if features['mcap_usd'] else "N/A",
                "inline": True
            },
            {
                "name": "\u200b",
                "value": "\u200b",
                "inline": False
            },
            {
                "name": "📈 Metrics",
                "value": f"**VolPulse:** {volpulse:.2f}× Liq\n**Buy/Sell:** {buysell:.2f}×\n**Txns (15m):** {buys}B / {sells}S",
                "inline": False
            },
            {
                "name": f"🎯 {regime} Score Breakdown",
                "value": score_text,
                "inline": False
            },
            {
                "name": "🛡️ Risk Assessment",
                "value": risk_display,
                "inline": False
            },
            {
                "name": "🔗 Quick Links",
                "value": f"[📊 Axiom]({axiom_link}) • [🦎 DexScreener]({pair_url})",
                "inline": False
            }
        ],
        "footer": {
            "text": f"FreshBot v2 • {regime} Regime • Risk: {risk_score}/100"
        },
        "timestamp": datetime.utcnow().isoformat()
    }
    
    # Handle DRY_RUN mode
    if DRY_RUN:
        print("\n" + "=" * 80)
        print(f"🔵 DRY_RUN - Would post: {features['symbol']} ({regime})")
        print(f"   Score: {score}/100 | Risk: {risk_score}/100")
        print(f"   VolPulse: {volpulse:.2f}× | Buy/Sell: {buysell:.2f}×")
        print(f"   Flags: {risk_display}")
        print("=" * 80 + "\n")
        return
    
    if not DISCORD_WEBHOOK:
        print("❌ No Discord webhook configured")
        return
    
    # Post to Discord
    try:
        print(f"\n📤 Posting: {features['symbol']} (score {score}, regime {regime}, risk {risk_score})...")
        r = requests.post(DISCORD_WEBHOOK, json={"embeds": [embed]}, timeout=15)
        
        if r.status_code == 204:
            print(f"   ✅ Posted successfully!")
        else:
            print(f"   ⚠️  HTTP {r.status_code}: {r.text}")
        
        r.raise_for_status()
        
    except Exception as e:
        print(f"   ❌ Error: {e}")

# core/notifier.py
# Discord webhook notification module with beautiful embeds
import json
import requests
from datetime import datetime
from .config import DISCORD_WEBHOOK, DRY_RUN

def post(m, score, parts):
    """
    Post a token alert to Discord with beautiful formatting.
    
    Args:
        m: Market data dict (from market.fetch_market)
        score: Total score for the token
        parts: Score breakdown dict (from scoring.score)
    """
    # Determine color based on score (green for high, yellow for medium, orange for low)
    if score >= 70:
        color = 0x00ff00  # Bright green
    elif score >= 60:
        color = 0x7fff00  # Chartreuse
    elif score >= 50:
        color = 0xffd700  # Gold
    else:
        color = 0xff8c00  # Orange
    
    # Format age nicely
    age_text = "Just Born! 🐣"
    if m['age_min'] is not None:
        age = m['age_min']
        if age < 1:
            age_text = f"{int(age * 60)}s old"
        elif age < 60:
            age_text = f"{age:.1f}m old"
        else:
            hours = age / 60
            age_text = f"{hours:.1f}h old"
    
    # Create Axiom.trade link with PAIR ADDRESS (not mint!)
    pair_address = m.get('pair_address')
    if pair_address:
        axiom_link = f"https://axiom.trade/meme/{pair_address}"
    else:
        # Fallback to mint if pair address not available
        axiom_link = f"https://axiom.trade/meme/{m['mint']}"
    
    # Build beautiful Discord embed
    embed = {
        "title": f"🚀 {m['symbol']}",
        "url": axiom_link,  # Clicking title goes to Axiom
        "description": f"**Score: {score}/100** {'🔥' if score >= 70 else '⭐' if score >= 60 else '✨'}\n\n",
        "color": color,
        "fields": [
            {
                "name": "⏰ Age",
                "value": age_text,
                "inline": True
            },
            {
                "name": "💰 Liquidity",
                "value": f"${int(m['liq_usd']):,}",
                "inline": True
            },
            {
                "name": "📊 Market Cap",
                "value": f"${int(m['mcap_usd']):,}" if m['mcap_usd'] else "N/A",
                "inline": True
            },
            {
                "name": "\u200b",  # Empty field for spacing
                "value": "\u200b",
                "inline": False
            },
            {
                "name": "🎯 Score Breakdown",
                "value": f"```\nLiquidity: {parts['liq']}/40\nMarket Cap: {parts['mc']}/25\nFreshness:  {parts['age']}/25\nSafety:     {parts['ratio']}/10\n```",
                "inline": False
            },
            {
                "name": "🔗 Quick Links",
                "value": f"[📊 Axiom]({axiom_link}) • [🦎 DexScreener]({m['pair_url']})",
                "inline": False
            }
        ],
        "footer": {
            "text": f"FreshBot • Found at {datetime.now().strftime('%H:%M:%S')}"
        },
        "timestamp": datetime.utcnow().isoformat()
    }
    
    # Check if we should actually post or just print (DRY_RUN mode)
    if DRY_RUN:
        print("\n" + "=" * 80)
        print("🔵 DRY_RUN MODE - Would post this to Discord:")
        print("=" * 80)
        print(f"Title: 🚀 {m['symbol']}")
        print(f"Score: {score}/100")
        print(f"Age: {age_text}")
        print(f"Liquidity: ${int(m['liq_usd']):,}")
        print(f"Market Cap: ${int(m['mcap_usd']):,}" if m['mcap_usd'] else "Market Cap: N/A")
        print(f"Pair Address: {pair_address}")
        print(f"Axiom Link: {axiom_link}")
        print(f"DexScreener: {m['pair_url']}")
        print("=" * 80)
        print("💡 To actually post, set DRY_RUN=0 in .env file")
        print("=" * 80 + "\n")
        return
    
    if not DISCORD_WEBHOOK:
        print("\n❌ ERROR: No Discord webhook configured!")
        print("   Set DISCORD_WEBHOOK in .env file\n")
        return
    
    # Post to Discord
    try:
        print(f"\n📤 Posting to Discord: {m['symbol']} (score {score})...")
        r = requests.post(DISCORD_WEBHOOK, json={"embeds": [embed]}, timeout=15)
        
        if r.status_code == 204:
            print(f"   ✅ Posted successfully to Discord!")
            print(f"   🔗 Axiom: {axiom_link}")
        elif r.status_code == 404:
            print(f"   ❌ ERROR: Webhook not found (404)")
            print(f"   Your webhook might be invalid or deleted")
        else:
            print(f"   ⚠️  Got HTTP {r.status_code}: {r.text}")
        
        r.raise_for_status()
        
    except requests.exceptions.RequestException as e:
        print(f"   ❌ ERROR posting to Discord: {e}")

# scripts/test_post.py
# Test the new beautiful Discord embed format
import json
import requests
import time
from datetime import datetime
from core.config import DISCORD_WEBHOOK, DRY_RUN

def main():
    """Test Discord webhook with the new beautiful format"""
    print("=" * 60)
    print("DISCORD WEBHOOK TEST - NEW BEAUTIFUL FORMAT")
    print("=" * 60)
    print(f"DRY_RUN = {DRY_RUN}")
    print(f"WEBHOOK = {DISCORD_WEBHOOK[:50]}..." if DISCORD_WEBHOOK else "WEBHOOK = None")
    print()
    
    if not DISCORD_WEBHOOK:
        print("❌ ERROR: No Discord webhook configured!")
        print("   Set DISCORD_WEBHOOK in .env file")
        return
    
    # Create a test embed with a REAL pair address
    # Using a known Raydium pair address for testing
    test_pair = "HYm5yiCqtRD3Gnx2mXUMz7sbuj2RRcneLxRDYD5Lxwgs"  # Example pair address
    axiom_link = f"https://axiom.trade/meme/{test_pair}"
    dex_link = f"https://dexscreener.com/solana/{test_pair}"
    
    embed = {
        "title": "🚀 TEST",
        "url": axiom_link,
        "description": "**Score: 75/100** 🔥\n\n",
        "color": 0x00ff00,  # Green
        "fields": [
            {
                "name": "⏰ Age",
                "value": "2.5m old",
                "inline": True
            },
            {
                "name": "💰 Liquidity",
                "value": "$25,400",
                "inline": True
            },
            {
                "name": "📊 Market Cap",
                "value": "$450,000",
                "inline": True
            },
            {
                "name": "\u200b",  # Spacing
                "value": "\u200b",
                "inline": False
            },
            {
                "name": "🎯 Score Breakdown",
                "value": "```\nLiquidity: 35/40\nMarket Cap: 22/25\nFreshness:  23/25\nSafety:     8/10\n```",
                "inline": False
            },
            {
                "name": "🔗 Quick Links",
                "value": f"[📊 Axiom]({axiom_link}) • [🦎 DexScreener]({dex_link})",
                "inline": False
            }
        ],
        "footer": {
            "text": f"FreshBot • Found at {datetime.now().strftime('%H:%M:%S')}"
        },
        "timestamp": datetime.utcnow().isoformat()
    }
    
    if DRY_RUN:
        print("⚠️  DRY_RUN is enabled (DRY_RUN=1 in .env)")
        print("   Printing embed preview:")
        print()
        print(json.dumps(embed, indent=2))
        print()
        print("💡 To actually post, set DRY_RUN=0 in .env file")
    else:
        print("📤 Posting beautiful test embed to Discord...")
        print(f"   Using PAIR address: {test_pair}")
        print(f"   Axiom link: {axiom_link}")
        print()
        try:
            r = requests.post(DISCORD_WEBHOOK, json={"embeds": [embed]}, timeout=15)
            print(f"   HTTP Status: {r.status_code}")
            
            if r.status_code == 204:
                print("   ✅ SUCCESS! Check your Discord channel!")
                print()
                print("   You should see a beautiful embed with:")
                print("   • 🚀 Token name as clickable title (goes to Axiom)")
                print("   • ⏰ Age displayed clearly")
                print("   • 💰 Liquidity formatted nicely")
                print("   • 📊 Market cap")
                print("   • 🎯 Score breakdown in a code block")
                print("   • 🔗 Quick links to Axiom (PAIR) and DexScreener")
                print("   • Color coded by score (green=best, gold=good, orange=ok)")
                print()
                print(f"   🔗 Try clicking the title or Axiom link!")
                print(f"      Should open: {axiom_link}")
            elif r.status_code == 404:
                print("   ❌ ERROR: Webhook not found (404)")
                print("   Your webhook URL might be invalid or deleted.")
            else:
                print(f"   ⚠️  Unexpected response: {r.text}")
            
            r.raise_for_status()
        except requests.exceptions.RequestException as e:
            print(f"   ❌ ERROR: {e}")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# scripts/test_enhanced_post.py - Test the enhanced Discord notification
"""
Test the new Discord notification format with:
- Token icon
- Clean embed UI
- Auto-generated live chart link
- Buy/Sell/Volume metrics

Usage: python -m scripts.test_enhanced_post
"""

import sys
import os

# Add project root to path so we can import core modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import notifier

# Sample market data (mimics what dex_poller.py passes)
sample_market = {
    "symbol": "BONK",
    "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # Real BONK address for testing
    "liq_usd": 125000,
    "mcap_usd": 850000,
    "age_min": 4.5,
    "pair_url": "https://dexscreener.com/solana/example",
    "price_usd": "0.00001234",
    "txns": {
        "m5": {"buys": 45, "sells": 23},
        "h1": {"buys": 234, "sells": 156}
    },
    "volume": {
        "m5": 12500,
        "h1": 89000
    }
}

sample_score = 78.5
sample_parts = {
    "liq": 35.2,
    "mc": 22.8,
    "age": 18.5,
    "ratio": 8.0
}

print("=" * 60)
print("Testing Enhanced Discord Notification")
print("=" * 60)
print()
print("Sample token:", sample_market["symbol"])
print("Mint address:", sample_market["mint"])
print("Score:", sample_score)
print()
print("This will:")
print("1. Fetch token metadata (name + icon) from Helius")
print("2. Generate auto-clickable live chart link")
print("3. Create rich Discord embed with all metrics")
print()
print("If DRY_RUN=1 in .env, it will just print the payload")
print("If DRY_RUN=0, it will actually post to Discord")
print()
print("-" * 60)
print()

# Call the enhanced notifier
notifier.post(sample_market, sample_score, sample_parts)

print()
print("=" * 60)
print("Test complete!")
print()
print("Check your console output above to see:")
print("- The JSON payload structure")
print("- The auto-generated chart link")
print()
print("If DRY_RUN=0, check your Discord channel for the post!")
print("=" * 60)

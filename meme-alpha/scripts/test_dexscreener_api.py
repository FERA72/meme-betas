#!/usr/bin/env python3
# scripts/test_dexscreener_api.py - Test DexScreener API endpoints
"""
Test which DexScreener API endpoints are currently working

Usage: python -m scripts.test_dexscreener_api
"""

import requests
import json

print("=" * 70)
print("Testing DexScreener API Endpoints")
print("=" * 70)
print()

# List of endpoints to test
endpoints = [
    ("Pairs (Solana)", "https://api.dexscreener.com/latest/dex/pairs/solana"),
    ("Search (Example)", "https://api.dexscreener.com/latest/dex/search?q=bonk"),
    ("Token Info", "https://api.dexscreener.com/latest/dex/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"),
]

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
}

for name, url in endpoints:
    print(f"Testing: {name}")
    print(f"URL: {url}")
    print("-" * 70)
    
    try:
        r = requests.get(url, timeout=10, headers=headers)
        print(f"Status Code: {r.status_code}")
        
        if r.status_code == 200:
            data = r.json()
            
            # Check if we got pairs data
            pairs = data.get("pairs", [])
            if pairs:
                print(f"✅ SUCCESS: Got {len(pairs)} pairs")
                print(f"Sample pair: {pairs[0].get('baseToken', {}).get('symbol', 'N/A')}")
            else:
                print(f"⚠️  Got response but no pairs data")
                print(f"Response keys: {list(data.keys())}")
        else:
            print(f"❌ FAILED: {r.status_code} {r.reason}")
            print(f"Response: {r.text[:200]}")
            
    except requests.exceptions.Timeout:
        print("❌ FAILED: Request timed out")
    except requests.exceptions.RequestException as e:
        print(f"❌ FAILED: Network error - {repr(e)}")
    except Exception as e:
        print(f"❌ FAILED: {repr(e)}")
    
    print()
    print()

print("=" * 70)
print("Test Complete")
print("=" * 70)
print()
print("If all endpoints failed, DexScreener API may be down.")
print("Try again in a few minutes or check: https://dexscreener.com")

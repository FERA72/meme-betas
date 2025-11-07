# Quick test to verify Helius scanning is working
import sys
import os

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import helius
from datetime import datetime, timezone

print("=" * 70)
print("TESTING HELIUS CONNECTION")
print("=" * 70)

try:
    # Test 1: Get recent signatures
    print("\n[TEST 1] Fetching recent Raydium signatures...")
    sigs = helius.get_recent_signatures(limit=10)
    
    if not sigs:
        print("❌ FAILED: No signatures returned")
        sys.exit(1)
    
    print(f"✅ SUCCESS: Got {len(sigs)} signatures")
    print(f"   Latest signature: {sigs[0]['signature'][:16]}...")
    
    # Test 2: Get transaction details
    print("\n[TEST 2] Fetching transaction details...")
    tx = helius.get_tx(sigs[0]['signature'])
    
    if not tx:
        print("❌ FAILED: Could not get transaction")
        sys.exit(1)
    
    print(f"✅ SUCCESS: Got transaction data")
    print(f"   Block time: {datetime.fromtimestamp(tx.get('blockTime', 0), tz=timezone.utc)}")
    
    # Test 3: Extract mints
    print("\n[TEST 3] Extracting token mints...")
    mints = helius.mints_from_tx(tx)
    
    print(f"✅ SUCCESS: Found {len(mints)} mints in transaction")
    if mints:
        for i, mint in enumerate(list(mints)[:3], 1):
            print(f"   {i}. {mint[:16]}...")
    
    print("\n" + "=" * 70)
    print("✅ ALL TESTS PASSED - Helius scanning is ready!")
    print("=" * 70)
    print("\nNow run: python runner.py")
    
except Exception as e:
    print(f"\n❌ ERROR: {repr(e)}")
    print("\nPossible issues:")
    print("1. Check HELIUS_API_KEY in .env file")
    print("2. Make sure you're in the venv: .\\venv\\Scripts\\Activate")
    print("3. Check your internet connection")
    sys.exit(1)

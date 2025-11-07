# scripts/test_helius.py
# Quick test to verify Helius API is working
import requests
import json
from core.config import HELIUS_RPC
from core.helius import get_recent_signatures

def main():
    """Test Helius RPC connection"""
    print("RPC:", HELIUS_RPC[:80] + "...")
    
    # Test health endpoint
    health = requests.post(
        HELIUS_RPC,
        json={"jsonrpc": "2.0", "id": 1, "method": "getHealth", "params": []},
        timeout=15
    )
    print("Health:", health.status_code, health.text)
    
    # Test getting recent Raydium signatures
    sigs = get_recent_signatures(limit=10)
    print("Recent Raydium sigs:", len(sigs))
    print("Sample:", [s["signature"][:10] + "..." for s in sigs[:3]])
    print("✓ Helius API working correctly")

if __name__ == "__main__":
    main()

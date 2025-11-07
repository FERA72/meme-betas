# scripts/test_post.py
# Test Discord webhook with enhanced format
import asyncio
from core.config import DISCORD_WEBHOOK, DRY_RUN
from core.notifier import post_signal

def main():
    """Test Discord posting with regime-aware format"""
    print("=" * 60)
    print("DISCORD TEST - ADVANCED BOT v2")
    print("=" * 60)
    print(f"DRY_RUN: {DRY_RUN}")
    print(f"WEBHOOK: {DISCORD_WEBHOOK[:50]}..." if DISCORD_WEBHOOK else "WEBHOOK: None")
    print()
    
    # Create test features
    test_features = {
        "symbol": "TEST",
        "mint": "8WQsKRXNjTdSpbDpwRAaZJfPxUEBvAEZ6eeQSt4bjACh",
        "pair_address": "HYm5yiCqtRD3Gnx2mXUMz7sbuj2RRcneLxRDYD5Lxwgs",
        "pair_url": "https://dexscreener.com/solana/HYm5yiCqtRD3Gnx2mXUMz7sbuj2RRcneLxRDYD5Lxwgs",
        "liq_usd": 25400,
        "mcap_usd": 450000,
        "price_usd": 0.0045,
        "age_min": 2.5,
        "vol_m15_usd": 38100,
        "buys_m15": 45,
        "sells_m15": 18,
    }
    
    # Test score breakdown (FRESH regime)
    test_breakdown = {
        "volpulse": 28.5,
        "liq": 22.3,
        "buysell": 16.8,
        "safety": 8.2,
        "holders": 6.5,
    }
    
    test_score = 82.3
    test_regime = "FRESH"
    test_risk_flags = ["LP_LOCKED"]
    test_risk_score = 15
    
    print("Posting test signal...")
    print(f"  Symbol: {test_features['symbol']}")
    print(f"  Score: {test_score}")
    print(f"  Regime: {test_regime}")
    print(f"  Risk: {test_risk_score}/100")
    print()
    
    post_signal(
        test_features,
        test_score,
        test_breakdown,
        test_regime,
        test_risk_flags,
        test_risk_score
    )
    
    if not DRY_RUN:
        print("\n✅ Check your Discord channel!")
        print("\nYou should see:")
        print("  • Regime indicator (🔥 FRESH)")
        print("  • Enhanced metrics (VolPulse, Buy/Sell ratio)")
        print("  • Risk assessment section")
        print("  • Color coding (green for high score)")
        print("  • Working Axiom link (pair address)")

if __name__ == "__main__":
    main()

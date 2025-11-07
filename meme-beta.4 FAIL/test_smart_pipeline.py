# test_smart_pipeline.py
"""
TEST SMART PIPELINE - Test Without Real Webhooks

Run this to test the observation system with real tokens!
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from data_sources.dexscreener_client import DexScreenerClient
from data_sources.birdeye_client import BirdEyeClient
from data_pipeline_v2.observation_tracker import ObservationTracker


async def main():
    """Quick test with a real token."""
    print()
    print("🧪 TESTING OBSERVATION TRACKER")
    print("=" * 60)
    print()
    
    # Initialize clients
    dex_client = DexScreenerClient()
    birdeye_client = BirdEyeClient(api_key="ee063c7ec72c40e6bd99caa112da802a")  # REPLACE_ME with your key
    
    # Create tracker with fast checking (10 seconds)
    tracker = ObservationTracker(
        dexscreener_client=dex_client,
        birdeye_client=birdeye_client,
        check_interval_seconds=10,
        max_concurrent_observations=10
    )
    
    # Test with BONK (a real token with liquidity)
    test_token = {
        'mint': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',
        'symbol': 'BONK',
        'name': 'Bonk'
    }
    
    print(f"🪙 Testing with: {test_token['symbol']}")
    print()
    
    # Start observing
    obs = await tracker.add_token(test_token['mint'], test_token)
    
    # Monitor for 2 minutes
    print("👀 Monitoring for 2 minutes...")
    print()
    
    for i in range(12):  # 12 x 10 seconds = 2 minutes
        await asyncio.sleep(10)
        
        if obs:
            grad = "✅ Graduated" if obs.has_graduated else "⏳ Watching"
            print(f"  {grad} | Trust: {obs.current_trust_score:.1f}/100 | Signals: {len(obs.trust_signals)}")
            
            if obs.entry_approved:
                print()
                print("🎉 TOKEN APPROVED FOR ENTRY!")
                break
            
            if obs.entry_rejected:
                print()
                print(f"❌ TOKEN REJECTED: {obs.rejection_reason}")
                break
    
    print()
    print("=" * 60)
    print("📊 FINAL RESULTS")
    print("=" * 60)
    
    if obs:
        print(f"Token: {obs.symbol}")
        print(f"Graduated: {'Yes' if obs.has_graduated else 'No'}")
        if obs.has_graduated:
            print(f"Platform: {obs.graduation_platform}")
            print(f"Liquidity: ${obs.current_liquidity:,.0f}")
            print(f"Price Change: {obs.price_change_pct:+.1f}%")
        print(f"Trust Score: {obs.current_trust_score:.1f}/100")
        print(f"Entry Decision: {'✅ APPROVED' if obs.entry_approved else '❌ REJECTED'}")
        if obs.entry_rejected:
            print(f"Reason: {obs.rejection_reason}")
    
    print()
    tracker.log_stats()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Test stopped")

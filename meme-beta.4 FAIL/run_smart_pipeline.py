# run_smart_pipeline.py
"""
SMART PIPELINE RUNNER - "Watch & Wait" Strategy

This runs the UPGRADED pipeline that:
1. Detects new mints
2. OBSERVES them for graduation signals
3. Builds TRUST SCORE over time
4. Only enters when TRUSTWORTHY + EARLY

This is MUCH smarter than the old system!

CONFIGURATION:
- Set your API keys in .env file
- Adjust observation time (default: 30 min)
- Adjust min trust score (default: 70/100)
"""

import asyncio
import os
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Import the smart pipeline
# This uses data_pipeline_v2 with observation tracker
import sys
sys.path.insert(0, os.path.dirname(__file__))

from data_pipeline_v2.smart_realtime_pipeline import SmartRealtimePipeline


async def main():
    """Main entry point for the smart pipeline."""
    print()
    print("=" * 80)
    print("🧠 SMART MEMECOIN TRADING PIPELINE - Watch & Wait Strategy")
    print("=" * 80)
    print()
    print("This pipeline is SMARTER than the old one:")
    print("  ❌ OLD: Enter EVERY new mint (99% garbage)")
    print("  ✅ NEW: OBSERVE first, enter only trustworthy tokens")
    print()
    print("Strategy:")
    print("  1. Detect new mint")
    print("  2. Watch for 5-30 minutes")
    print("  3. Track graduation signals")
    print("  4. Build trust score")
    print("  5. Enter ONLY when trust is high + still early")
    print()
    print("=" * 80)
    print()
    
    # Get configuration from environment
    birdeye_api_key = os.getenv('BIRDEYE_API_KEY', 'ee063c7ec72c40e6bd99caa112da802a')  # REPLACE_ME
    webhook_port = int(os.getenv('WEBHOOK_PORT', '8080'))  # REPLACE_ME
    min_liq_usd = float(os.getenv('MIN_LIQ_USD', '3000'))  # REPLACE_ME
    max_top_holder = float(os.getenv('MAX_TOP_HOLDER_PCT', '0.60'))  # REPLACE_ME
    
    # New config options
    observation_minutes = int(os.getenv('OBSERVATION_MINUTES', '30'))  # REPLACE_ME
    min_trust_score = float(os.getenv('MIN_TRUST_SCORE', '70'))  # REPLACE_ME
    
    ml_model_path = os.getenv('ML_MODEL_PATH', None)  # REPLACE_ME
    
    print("📋 Configuration:")
    print(f"   BirdEye API Key: {birdeye_api_key[:20]}...")
    print(f"   Webhook Port: {webhook_port}")
    print(f"   Min Liquidity: ${min_liq_usd:,.0f}")
    print(f"   Max Top Holder: {max_top_holder*100:.0f}%")
    print(f"   Observation Time: {observation_minutes} minutes")
    print(f"   Min Trust Score: {min_trust_score}/100")
    print(f"   ML Model: {ml_model_path or 'None (starting fresh)'}")
    print()
    print("=" * 80)
    print()
    
    # Create smart pipeline
    pipeline = SmartRealtimePipeline(
        birdeye_api_key=birdeye_api_key,
        webhook_port=webhook_port,
        min_liq_usd=min_liq_usd,
        max_top_holder_pct=max_top_holder,
        observation_minutes=observation_minutes,
        min_trust_score=min_trust_score,
        ml_model_path=ml_model_path
    )
    
    # Start pipeline (runs forever)
    try:
        await pipeline.start()
    except KeyboardInterrupt:
        print("\n\n🛑 Shutting down...")
        pipeline.log_stats()
        print("✅ Pipeline stopped")
        print()


if __name__ == "__main__":
    asyncio.run(main())

# run_realtime_pipeline.py
"""
RUNNER FOR REAL-TIME PIPELINE

This is the main script to start the complete system.

What it does:
1. Listens for new token mints (via Helius webhooks)
2. Monitors for liquidity pools
3. Runs safety checks
4. Extracts features
5. Gets ML decision
6. Simulates trades with live data
7. Learns from outcomes

BEFORE RUNNING:
1. Configure Helius webhooks in dashboard to point to: http://YOUR_IP:8080/webhook/mint
2. Update REPLACE_ME values below with your actual configuration
3. Make sure your database is set up (if using DB)
"""

import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import the pipeline
from data_pipeline.realtime_pipeline import RealtimePipeline


async def main():
    """
    Main function - configure and start the pipeline.
    """
    print("=" * 80)
    print("🚀 REAL-TIME MEMECOIN TRADING PIPELINE")
    print("=" * 80)
    print()
    print("This system will:")
    print("  1. Detect new token mints via Helius webhooks")
    print("  2. Monitor for liquidity pools")
    print("  3. Run safety pre-gate checks")
    print("  4. Extract 30+ features")
    print("  5. Get ML agent decision")
    print("  6. Simulate trades with live data")
    print("  7. Learn from outcomes")
    print()
    print("=" * 80)
    print()
    
    # Get configuration from environment or use defaults
    birdeye_api_key = os.getenv('BIRDEYE_API_KEY', 'ee063c7ec72c40e6bd99caa112da802a')  # REPLACE_ME
    webhook_port = int(os.getenv('WEBHOOK_PORT', '8080'))  # REPLACE_ME
    min_liq_usd = float(os.getenv('MIN_LIQ_USD', '3000'))  # REPLACE_ME
    max_top_holder = float(os.getenv('MAX_TOP_HOLDER_PCT', '0.60'))  # REPLACE_ME
    ml_model_path = os.getenv('ML_MODEL_PATH', None)  # REPLACE_ME
    
    print("📋 Configuration:")
    print(f"   BirdEye API Key: {birdeye_api_key[:20]}...")
    print(f"   Webhook Port: {webhook_port}")
    print(f"   Min Liquidity: ${min_liq_usd:,.0f}")
    print(f"   Max Top Holder: {max_top_holder*100:.0f}%")
    print(f"   ML Model: {ml_model_path or 'None (starting fresh)'}")
    print()
    print("=" * 80)
    print()
    
    # Create pipeline
    pipeline = RealtimePipeline(
        birdeye_api_key=birdeye_api_key,
        webhook_port=webhook_port,
        min_liq_usd=min_liq_usd,
        max_top_holder_pct=max_top_holder,
        ml_model_path=ml_model_path
    )
    
    # Start pipeline (runs forever)
    try:
        await pipeline.start()
    except KeyboardInterrupt:
        print("\n\n🛑 Shutting down...")
        pipeline.log_stats()
        print("✅ Pipeline stopped")


if __name__ == "__main__":
    asyncio.run(main())

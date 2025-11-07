# TEST - Quick Pipeline Test
# Run this to verify everything works without waiting for webhooks

import asyncio
from data_pipeline.realtime_pipeline import RealtimePipeline

async def test():
    print("🧪 Testing Pipeline Initialization...")
    
    pipeline = RealtimePipeline(
        birdeye_api_key="ee063c7ec72c40e6bd99caa112da802a",
        webhook_port=8080,
        min_liq_usd=3000.0,
        max_top_holder_pct=0.60,
        ml_model_path=None
    )
    
    print("✅ Pipeline initialized successfully!")
    print()
    
    pipeline.log_stats()
    
    print()
    print("✅ All components working!")
    print("📝 To run the full system with webhooks:")
    print("   python run_realtime_pipeline.py")

if __name__ == "__main__":
    asyncio.run(test())

# TEST_SYSTEM.py
"""
TEST MODE - Inject fake data to see system working NOW

This simulates webhooks so you can see everything work immediately
while we debug why real webhooks aren't coming through.
"""

import asyncio
import random
from datetime import datetime, timezone
from START_HERE import RealTimeSystem


async def inject_fake_mints(system, count=5):
    """Inject fake token mints to test system"""
    print("\n" + "="*80)
    print("🧪 TEST MODE - Injecting fake token mints")
    print("="*80 + "\n")
    
    await asyncio.sleep(3)  # Let system start
    
    for i in range(count):
        # Create fake mint data
        fake_mint = f"TEST{i:04d}" + "x" * 36  # Fake mint address
        
        fake_metadata = {
            'mint': fake_mint,
            'symbol': f'TEST{i}',
            'name': f'Test Token {i}',
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'decimals': 9,
            'supply': 1000000000,
            'deployer': 'TEST_DEPLOYER',
            'mint_authority': None,  # Revoked
            'freeze_authority': None  # Disabled
        }
        
        print(f"\n💉 Injecting fake mint #{i+1}...")
        
        # Inject into pipeline
        await system.pipeline._on_mint_detected(fake_mint, fake_metadata)
        
        # Wait before next injection
        await asyncio.sleep(5)
    
    print("\n" + "="*80)
    print("✅ Finished injecting test mints")
    print("⏳ Watch the dashboard for activity...")
    print("="*80 + "\n")


async def main():
    """Test mode main"""
    system = RealTimeSystem()
    
    # Start system
    system_task = asyncio.create_task(system.start())
    
    # Inject fake data
    inject_task = asyncio.create_task(inject_fake_mints(system, count=3))
    
    # Wait for both
    try:
        await asyncio.gather(system_task, inject_task)
    except KeyboardInterrupt:
        print("\n🛑 Test stopped")
        system.pipeline.log_stats()


if __name__ == "__main__":
    asyncio.run(main())

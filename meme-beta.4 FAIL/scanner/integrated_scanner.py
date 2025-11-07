# scanner/integrated_scanner.py
"""
INTEGRATED SCANNER V2 - BIRDEYE PRIMARY (FREE API)

Uses BirdEye free API as main data source.
Falls back to PumpFun if needed.
"""

import asyncio
import logging
import sys
import os
from pathlib import Path
from typing import Dict, List
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from scanner.birdeye_scanner import BirdEyeScanner

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IntegratedScanner:
    """
    Integrated scanner - BirdEye only (simplified)
    """
    
    def __init__(self):
        load_dotenv()
        self.birdeye_scanner = BirdEyeScanner()
        
        logger.info("✅ Integrated Scanner initialized (BirdEye)")
    
    async def initialize(self):
        """Initialize all scanners"""
        await self.birdeye_scanner.initialize()
        logger.info("🔌 Scanner ready")
    
    async def close(self):
        """Close all scanners"""
        await self.birdeye_scanner.close()
        logger.info("🔌 Scanner closed")
    
    async def scan(self) -> List[Dict]:
        """
        Main scan function
        """
        try:
            tokens = await self.birdeye_scanner.scan()
            if tokens:
                logger.info(f"✅ Found {len(tokens)} quality tokens")
            return tokens
        except Exception as e:
            logger.error(f"❌ Scan failed: {e}")
            return []


async def main():
    """Test integrated scanner"""
    scanner = IntegratedScanner()
    
    try:
        await scanner.initialize()
        tokens = await scanner.scan()
        
        print("\n" + "=" * 80)
        print(f"INTEGRATED SCAN: Found {len(tokens)} tokens")
        print("=" * 80)
        
        for i, token in enumerate(tokens, 1):
            print(f"\n{i}. {token['symbol']} from {token['source']}")
            print(f"   Liquidity: ${token.get('liquidity_usd', 0):,.0f}")
            print(f"   Volume 24h: ${token.get('volume_24h_usd', 0):,.0f}")
    
    finally:
        await scanner.close()


if __name__ == "__main__":
    asyncio.run(main())

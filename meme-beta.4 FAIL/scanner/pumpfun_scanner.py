# scanner/pumpfun_scanner.py - Line 1-60 FIXED
"""
PUMP.FUN SCANNER - Bonding Curve Token Discovery
"""

import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Set, Optional, Tuple  # FIXED: Added Tuple
import sys
from pathlib import Path
import os
from dotenv import load_dotenv

# Add project root
sys.path.append(str(Path(__file__).parent.parent))

# Our modules
from pumpfun.client import create_pumpfun_client
from birdeye.client import create_birdeye_client

logger = logging.getLogger(__name__)


class PumpFunScanner:
    """Pump.fun token scanner"""
    
    def __init__(
        self,
        helius_api_key: str,
        birdeye_api_key: str = "ee063c7ec72c40e6bd99caa112da802a"
    ):
        self.pumpfun = create_pumpfun_client(helius_api_key)
        self.birdeye = create_birdeye_client(birdeye_api_key)
        
        self.seen_mints: Set[str] = set()
        self.processed_mints: Set[str] = set()
        
        self.stats = {
            'tokens_discovered': 0,
            'tokens_analyzed': 0,
            'tokens_forwarded': 0,
            'tokens_too_early': 0,
            'tokens_too_late': 0,
            'tokens_low_momentum': 0,
            'tokens_low_retention': 0
        }
    
    async def initialize(self):
        """Initialize scanner"""
        pass
    
    async def close(self):
        """Cleanup resources"""
        try:
            await self.pumpfun.close()
        except:
            pass
        try:
            await self.birdeye.close()
        except:
            pass
    
    async def scan(self) -> List[Dict]:
        """
        Scan for tokens
        
        Returns list of tokens ready for trading
        """
        try:
            # Get new tokens
            new_tokens = await self.pumpfun.get_new_tokens(limit=20)
            
            result = []
            for token in new_tokens:
                if token['mint'] not in self.seen_mints:
                    self.seen_mints.add(token['mint'])
                    result.append(token)
            
            return result
        except Exception as e:
            logger.error(f"PumpFun scan error: {e}")
            return []


async def main():
    """Test scanner"""
    load_dotenv()
    
    helius_key = os.getenv('HELIUS_API_KEY')
    
    if not helius_key:
        print("❌ HELIUS_API_KEY not set")
        return
    
    scanner = PumpFunScanner(helius_api_key=helius_key)
    
    try:
        await scanner.initialize()
        tokens = await scanner.scan()
        print(f"Found {len(tokens)} PumpFun tokens")
    finally:
        await scanner.close()


if __name__ == "__main__":
    asyncio.run(main())

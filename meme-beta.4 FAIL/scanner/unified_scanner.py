# scanner/unified_scanner.py
"""
UNIFIED SCANNER - ROBUST VERSION
Handles API failures gracefully, continues even if some sources fail
"""

import asyncio
import logging
from typing import Dict, List, Set, Optional
from datetime import datetime, timezone
from pathlib import Path
import sys

# Add parent to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from data_sources.birdeye_client import BirdEyeClient
from data_sources.dexscreener_client import DexScreenerClient
from data_sources.pumpfun_client import PumpFunClient

logger = logging.getLogger(__name__)


class UnifiedScanner:
    """
    Unified scanner - ROBUST version that handles failures
    
    Key features:
    - Continues even if APIs fail
    - Returns whatever data it can get
    - Logs warnings but doesn't crash
    """
    
    def __init__(
        self,
        birdeye_api_key: str = "ee063c7ec72c40e6bd99caa112da802a",
        helius_api_key: Optional[str] = None
    ):
        """
        Initialize unified scanner
        
        Args:
            birdeye_api_key: BirdEye API key (default provided)
            helius_api_key: Helius API key (optional, for Pump.fun)
        """
        # Create all API clients
        self.birdeye = BirdEyeClient(api_key=birdeye_api_key)
        self.dexscreener = DexScreenerClient()
        self.pumpfun = PumpFunClient(helius_api_key=helius_api_key)
        
        # Track tokens we've already seen (avoid duplicates)
        self.seen_mints: Set[str] = set()
        
        # Track which sources are working
        self.source_status = {
            'birdeye': True,
            'dexscreener': True,
            'pumpfun': True
        }
        
        # Track consecutive failures per source
        self.failure_counts = {
            'birdeye': 0,
            'dexscreener': 0,
            'pumpfun': 0
        }
        
        logger.info("✅ Unified scanner initialized")
    
    async def initialize(self):
        """Initialize scanner"""
        logger.info("Scanner ready")
    
    async def close(self):
        """Close all API clients"""
        await self.birdeye.close()
        await self.dexscreener.close()
        await self.pumpfun.close()
        logger.info("✅ Scanner closed")
    
    def normalize_token(self, raw_token: Dict, source: str) -> Dict:
        """Normalize token data to standard format"""
        normalized = {
            'source': source,
            'discovered_at': datetime.now(timezone.utc),
            'raw_data': raw_token
        }
        
        if source == 'birdeye':
            normalized.update({
                'mint': raw_token.get('address', ''),
                'symbol': raw_token.get('symbol', 'UNKNOWN'),
                'name': raw_token.get('name', 'Unknown'),
                'price_usd': float(raw_token.get('price', 0) or 0),
                'liquidity_usd': float(raw_token.get('liquidity', 0) or 0),
                'volume_24h_usd': float(raw_token.get('v24hUSD', 0) or 0),
                'market_cap_usd': float(raw_token.get('mc', 0) or 0),
                'price_change_24h_pct': float(raw_token.get('v24hChangePercent', 0) or 0),
            })
        
        elif source == 'dexscreener':
            base_token = raw_token.get('baseToken', {})
            liquidity = raw_token.get('liquidity', {})
            volume = raw_token.get('volume', {})
            price_change = raw_token.get('priceChange', {})
            txns = raw_token.get('txns', {})
            
            normalized.update({
                'mint': base_token.get('address', ''),
                'symbol': base_token.get('symbol', 'UNKNOWN'),
                'name': base_token.get('name', 'Unknown'),
                'price_usd': float(raw_token.get('priceUsd', 0) or 0),
                'liquidity_usd': float(liquidity.get('usd', 0) or 0),
                'volume_24h_usd': float(volume.get('h24', 0) or 0),
                'volume_1h_usd': float(volume.get('h1', 0) or 0),
                'market_cap_usd': float(raw_token.get('fdv', 0) or 0),
                'price_change_24h_pct': float(price_change.get('h24', 0) or 0),
                'price_change_1h_pct': float(price_change.get('h1', 0) or 0),
                'buy_count_24h': txns.get('h24', {}).get('buys', 0),
                'sell_count_24h': txns.get('h24', {}).get('sells', 0),
            })
        
        elif source == 'pumpfun':
            normalized.update(self.pumpfun.normalize_pumpfun_token(raw_token))
        
        # Calculate buy/sell ratio if we have the data
        buy_count = normalized.get('buy_count_24h', 0)
        sell_count = normalized.get('sell_count_24h', 0)
        if sell_count > 0:
            normalized['buy_sell_ratio'] = buy_count / sell_count
        else:
            normalized['buy_sell_ratio'] = 0
        
        return normalized
    
    async def enrich_token(self, token: Dict) -> Dict:
        """
        Enrich token with additional data - SKIP ON ERRORS
        
        We skip enrichment if APIs are failing to avoid breaking the scan
        """
        mint = token['mint']
        
        # Only enrich BirdEye/DexScreener tokens
        if token['source'] in ['birdeye', 'dexscreener']:
            try:
                # Get trade data (skip on error)
                trade_data = await self.birdeye.get_token_trade_data(mint)
                if trade_data:
                    token['buy_count_24h'] = trade_data.get('buy', 0)
                    token['sell_count_24h'] = trade_data.get('sell', 0)
                    token['unique_buyers_24h'] = trade_data.get('uniqueBuyers', 0)
                    token['unique_sellers_24h'] = trade_data.get('uniqueSellers', 0)
                    
                    if token['sell_count_24h'] > 0:
                        token['buy_sell_ratio'] = token['buy_count_24h'] / token['sell_count_24h']
                
                # Get security info (skip on error)
                security = await self.birdeye.get_token_security(mint)
                if security:
                    token['is_honeypot'] = security.get('isHoneypot', False)
                    token['is_mintable'] = security.get('isMintable', False)
                    token['is_freezable'] = security.get('isFreezable', False)
                    token['top10_holder_percent'] = security.get('top10HolderPercent', 0)
                    token['owner_percent'] = security.get('ownerPercentage', 0)
            
            except Exception as e:
                # Silently skip enrichment on error
                logger.debug(f"Enrichment failed for {mint[:8]}: {e}")
        
        return token
    
    async def scan_birdeye(self) -> List[Dict]:
        """
        Scan BirdEye - HANDLES FAILURES
        """
        if not self.source_status['birdeye']:
            logger.debug("BirdEye disabled due to previous failures")
            return []
        
        logger.info("🔍 Scanning BirdEye...")
        
        try:
            # Get trending tokens with REDUCED limit
            raw_tokens = await self.birdeye.get_trending_tokens(time_frame="1h", limit=20)
            
            if not raw_tokens:
                self.failure_counts['birdeye'] += 1
                if self.failure_counts['birdeye'] >= 3:
                    self.source_status['birdeye'] = False
                    logger.warning("⚠️  BirdEye disabled after 3 failures")
                return []
            
            # Success! Reset failure count
            self.failure_counts['birdeye'] = 0
            
            # Normalize
            tokens = []
            for raw_token in raw_tokens:
                mint = raw_token.get('address')
                if mint and mint not in self.seen_mints:
                    normalized = self.normalize_token(raw_token, 'birdeye')
                    tokens.append(normalized)
                    self.seen_mints.add(mint)
            
            logger.info(f"✅ BirdEye: {len(tokens)} new tokens")
            return tokens
        
        except Exception as e:
            logger.warning(f"BirdEye scan failed: {str(e)[:100]}")
            self.failure_counts['birdeye'] += 1
            return []
    
    async def scan_dexscreener(self) -> List[Dict]:
        """
        Scan DexScreener - HANDLES CLOUDFLARE BLOCKS
        """
        if not self.source_status['dexscreener']:
            logger.debug("DexScreener disabled due to Cloudflare blocks")
            return []
        
        logger.info("🔍 Scanning DexScreener...")
        
        try:
            raw_pairs = await self.dexscreener.get_trending_pairs()
            
            if not raw_pairs:
                self.failure_counts['dexscreener'] += 1
                if self.failure_counts['dexscreener'] >= 3:
                    self.source_status['dexscreener'] = False
                    logger.warning("⚠️  DexScreener disabled (likely Cloudflare)")
                return []
            
            # Success! Reset failure count
            self.failure_counts['dexscreener'] = 0
            
            # Normalize
            tokens = []
            for raw_pair in raw_pairs:
                base_token = raw_pair.get('baseToken', {})
                mint = base_token.get('address')
                if mint and mint not in self.seen_mints:
                    normalized = self.normalize_token(raw_pair, 'dexscreener')
                    tokens.append(normalized)
                    self.seen_mints.add(mint)
            
            logger.info(f"✅ DexScreener: {len(tokens)} new tokens")
            return tokens
        
        except Exception as e:
            logger.warning(f"DexScreener scan failed: {str(e)[:100]}")
            self.failure_counts['dexscreener'] += 1
            return []
    
    async def scan_pumpfun(self) -> List[Dict]:
        """
        Scan Pump.fun - HANDLES API UNAVAILABILITY
        """
        if not self.source_status['pumpfun']:
            logger.debug("Pump.fun disabled due to API issues")
            return []
        
        logger.info("🔍 Scanning Pump.fun...")
        
        try:
            raw_tokens = await self.pumpfun.get_new_tokens(limit=20)
            
            if not raw_tokens:
                self.failure_counts['pumpfun'] += 1
                if self.failure_counts['pumpfun'] >= 5:
                    # Pump.fun is often unreliable, wait longer before disabling
                    self.source_status['pumpfun'] = False
                    logger.warning("⚠️  Pump.fun disabled (API unavailable)")
                return []
            
            # Success! Reset failure count
            self.failure_counts['pumpfun'] = 0
            
            # Normalize
            tokens = []
            for raw_token in raw_tokens:
                mint = raw_token.get('mint')
                if mint and mint not in self.seen_mints:
                    normalized = self.normalize_token(raw_token, 'pumpfun')
                    tokens.append(normalized)
                    self.seen_mints.add(mint)
            
            logger.info(f"✅ Pump.fun: {len(tokens)} new tokens")
            return tokens
        
        except Exception as e:
            logger.warning(f"Pump.fun scan failed: {str(e)[:100]}")
            self.failure_counts['pumpfun'] += 1
            return []
    
    async def scan(self) -> List[Dict]:
        """
        Main scan function - ROBUST, continues even if sources fail
        
        Returns whatever data it can get from working sources
        """
        logger.info("=" * 80)
        logger.info("🚀 STARTING UNIFIED SCAN")
        logger.info("=" * 80)
        
        # Scan all sources in parallel
        birdeye_tokens, dexscreener_tokens, pumpfun_tokens = await asyncio.gather(
            self.scan_birdeye(),
            self.scan_dexscreener(),
            self.scan_pumpfun()
        )
        
        # Combine all tokens
        all_tokens = birdeye_tokens + dexscreener_tokens + pumpfun_tokens
        
        # Enrich tokens (only first 10 to save API calls)
        if all_tokens:
            logger.info(f"💎 Enriching top {min(10, len(all_tokens))} tokens...")
            enriched_tokens = []
            
            for token in all_tokens[:10]:
                enriched = await self.enrich_token(token)
                enriched_tokens.append(enriched)
                await asyncio.sleep(0.2)  # Delay between enrichments
            
            # Add unenriched tokens
            if len(all_tokens) > 10:
                enriched_tokens.extend(all_tokens[10:])
        else:
            enriched_tokens = []
        
        logger.info("=" * 80)
        logger.info(f"✅ SCAN COMPLETE: {len(enriched_tokens)} total tokens")
        logger.info(f"   - BirdEye: {len(birdeye_tokens)}")
        logger.info(f"   - DexScreener: {len(dexscreener_tokens)}")
        logger.info(f"   - Pump.fun: {len(pumpfun_tokens)}")
        
        # Show status of sources
        working_sources = [k for k, v in self.source_status.items() if v]
        if len(working_sources) < 3:
            logger.warning(f"   ⚠️  Working sources: {', '.join(working_sources)}")
        
        logger.info("=" * 80)
        
        return enriched_tokens


# Test function
async def main():
    """Test the unified scanner"""
    scanner = UnifiedScanner()
    
    try:
        await scanner.initialize()
        
        # Run a scan
        tokens = await scanner.scan()
        
        # Print results
        print("\n" + "=" * 80)
        print(f"FOUND {len(tokens)} TOKENS")
        print("=" * 80)
        
        if tokens:
            for i, token in enumerate(tokens[:10], 1):
                print(f"\n{i}. {token['symbol']} ({token['source'].upper()})")
                print(f"   Mint: {token['mint'][:8]}...")
                print(f"   Price: ${token.get('price_usd', 0):.8f}")
                print(f"   Liquidity: ${token.get('liquidity_usd', 0):,.0f}")
                print(f"   Volume 24h: ${token.get('volume_24h_usd', 0):,.0f}")
        else:
            print("\n⚠️  No tokens found this scan")
            print("This is normal if APIs are having issues")
            print("The scanner will keep trying on next scan")
    
    finally:
        await scanner.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%H:%M:%S'
    )
    
    asyncio.run(main())

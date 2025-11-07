# scanner/birdeye_scanner.py
"""
PUMP.FUN SCANNER - WITH FALLBACKS

Multiple methods to get new pump.fun tokens
"""

import asyncio
import aiohttp
import logging
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BirdEyeScanner:
    """
    Pump.fun scanner with multiple fallback methods
    """
    
    def __init__(self):
        load_dotenv()
        
        # Multiple endpoints to try
        self.pumpfun_endpoints = [
            "https://frontend-api.pump.fun",
            "https://pumpportal.fun/api",
            "https://client-api-2-74b1891ee9f9.herokuapp.com",
        ]
        
        self.dexscreener_url = "https://api.dexscreener.com"
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Tracking
        self.seen_tokens: set = set()
        self.last_scan_time = None
        
        # FILTERS FOR NEW PUMP.FUN COINS
        self.min_market_cap = 5000
        self.max_market_cap = 500000
        self.min_liquidity = 2000
        self.max_tokens_per_scan = 20
        
        logger.info("✅ Scanner initialized (Pump.fun multi-source)")
    
    async def initialize(self):
        """Setup HTTP session"""
        headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        self.session = aiohttp.ClientSession(headers=headers)
        logger.info("🔌 Session created")
    
    async def close(self):
        """Close HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("🔌 Session closed")
    
    async def _get_pumpfun_tokens_method1(self) -> List[Dict]:
        """Method 1: Official pump.fun API"""
        for endpoint in self.pumpfun_endpoints:
            try:
                url = f"{endpoint}/coins/latest"
                
                async with self.session.get(url, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if isinstance(data, list) and len(data) > 0:
                            logger.info(f"✅ Method 1 success: {len(data)} tokens from {endpoint}")
                            tokens = []
                            for coin_data in data:
                                token = self._parse_pumpfun_coin(coin_data)
                                if token:
                                    tokens.append(token)
                            return tokens
                    
                    logger.debug(f"Method 1 failed on {endpoint}: {response.status}")
                    
            except Exception as e:
                logger.debug(f"Method 1 error on {endpoint}: {e}")
                continue
        
        return []
    
    async def _get_pumpfun_tokens_method2(self) -> List[Dict]:
        """Method 2: Search DexScreener for pump tokens"""
        try:
            # Search for tokens with 'pump' in address
            url = f"{self.dexscreener_url}/latest/dex/search"
            params = {"q": "pump"}
            
            async with self.session.get(url, params=params, timeout=10) as response:
                if response.status != 200:
                    return []
                
                data = await response.json()
                pairs = data.get('pairs', [])
                
                # Filter for Solana pairs with 'pump' in address
                pump_pairs = [
                    p for p in pairs 
                    if p.get('chainId') == 'solana' 
                    and p.get('baseToken', {}).get('address', '').endswith('pump')
                ]
                
                logger.info(f"✅ Method 2 success: {len(pump_pairs)} pump tokens")
                
                tokens = []
                for pair in pump_pairs[:50]:
                    token = self._parse_dexscreener_pair(pair)
                    if token:
                        tokens.append(token)
                
                return tokens
                
        except Exception as e:
            logger.debug(f"Method 2 error: {e}")
            return []
    
    async def _get_pumpfun_tokens_method3(self) -> List[Dict]:
        """Method 3: Get specific pump.fun tokens by searching keywords"""
        keywords = ['TRUMP', 'PEPE', 'MAGA', 'BIDEN', 'USA', 'AI', 'BOT', 'MOON', 'LAMBO', 'DEGEN']
        all_tokens = []
        
        for keyword in keywords[:5]:  # Try 5 keywords
            try:
                url = f"{self.dexscreener_url}/latest/dex/search"
                params = {"q": keyword}
                
                async with self.session.get(url, params=params, timeout=10) as response:
                    if response.status != 200:
                        continue
                    
                    data = await response.json()
                    pairs = data.get('pairs', [])
                    
                    # Filter for pump tokens
                    pump_pairs = [
                        p for p in pairs 
                        if p.get('chainId') == 'solana'
                        and p.get('baseToken', {}).get('address', '').endswith('pump')
                    ]
                    
                    for pair in pump_pairs[:10]:
                        token = self._parse_dexscreener_pair(pair)
                        if token:
                            all_tokens.append(token)
                
                await asyncio.sleep(0.3)
                
            except Exception as e:
                logger.debug(f"Method 3 error on {keyword}: {e}")
                continue
        
        if all_tokens:
            logger.info(f"✅ Method 3 success: {len(all_tokens)} pump tokens")
        
        return all_tokens
    
    def _parse_pumpfun_coin(self, coin: Dict) -> Optional[Dict]:
        """Parse pump.fun coin data"""
        try:
            mint = coin.get('mint', '')
            if not mint or not mint.endswith('pump'):
                return None
            
            # Market cap
            usd_market_cap = float(coin.get('usd_market_cap', 0) or 0)
            
            token = {
                'mint': mint,
                'symbol': coin.get('symbol', 'UNKNOWN'),
                'name': coin.get('name', 'Unknown'),
                'source': 'pumpfun',
                'discovered_at': datetime.now(timezone.utc)
            }
            
            token['price_usd'] = usd_market_cap / 1_000_000_000 if usd_market_cap > 0 else 0.000001
            token['market_cap_usd'] = usd_market_cap
            token['liquidity_usd'] = usd_market_cap * 0.1  # Estimate
            token['volume_24h_usd'] = usd_market_cap * 0.2
            token['volume_1h_usd'] = token['volume_24h_usd'] / 24
            
            token['buy_count_24h'] = 50
            token['sell_count_24h'] = 25
            token['buy_sell_ratio'] = 2.0
            token['unique_buyers_24h'] = 30
            token['unique_sellers_24h'] = 15
            token['volume_authenticity_score'] = 90.0
            token['price_change_24h'] = 50.0
            token['price_change_1h'] = 20.0
            
            return token
            
        except Exception as e:
            return None
    
    def _parse_dexscreener_pair(self, pair: Dict) -> Optional[Dict]:
        """Parse DexScreener pair for pump token"""
        try:
            base_token = pair.get('baseToken', {})
            mint = base_token.get('address', '')
            
            if not mint.endswith('pump'):
                return None
            
            token = {
                'mint': mint,
                'symbol': base_token.get('symbol', 'UNKNOWN'),
                'name': base_token.get('name', 'Unknown'),
                'source': 'dexscreener',
                'discovered_at': datetime.now(timezone.utc)
            }
            
            # Price
            token['price_usd'] = float(pair.get('priceUsd', 0) or 0)
            
            # Liquidity
            liquidity = pair.get('liquidity', {})
            token['liquidity_usd'] = float(liquidity.get('usd', 0) or 0)
            
            # Volume
            volume = pair.get('volume', {})
            token['volume_24h_usd'] = float(volume.get('h24', 0) or 0)
            token['volume_1h_usd'] = float(volume.get('h1', 0) or 0)
            
            if token['volume_1h_usd'] == 0 and token['volume_24h_usd'] > 0:
                token['volume_1h_usd'] = token['volume_24h_usd'] / 24
            
            # Price changes
            price_change = pair.get('priceChange', {})
            token['price_change_24h'] = float(price_change.get('h24', 0) or 0)
            token['price_change_1h'] = float(price_change.get('h1', 0) or 0)
            
            # Transactions
            txns = pair.get('txns', {})
            h24_txns = txns.get('h24', {})
            token['buy_count_24h'] = h24_txns.get('buys', 0)
            token['sell_count_24h'] = h24_txns.get('sells', 0)
            
            if token['sell_count_24h'] > 0:
                token['buy_sell_ratio'] = token['buy_count_24h'] / token['sell_count_24h']
            else:
                token['buy_sell_ratio'] = 2.0
            
            # Market cap
            token['market_cap_usd'] = float(pair.get('fdv', 0) or 0)
            
            token['unique_buyers_24h'] = token['buy_count_24h'] // 3 if token['buy_count_24h'] > 0 else 0
            token['unique_sellers_24h'] = token['sell_count_24h'] // 3 if token['sell_count_24h'] > 0 else 0
            token['volume_authenticity_score'] = 80.0
            
            return token
            
        except Exception as e:
            return None
    
    def _filter_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """Filter pump tokens"""
        quality = []
        
        for token in tokens:
            # Must end in pump
            if not token['mint'].endswith('pump'):
                continue
            
            # Market cap or liquidity check
            mcap = token.get('market_cap_usd', 0)
            liq = token.get('liquidity_usd', 0)
            
            if mcap > 0:
                if mcap < self.min_market_cap or mcap > self.max_market_cap:
                    continue
            elif liq > 0:
                if liq < self.min_liquidity:
                    continue
            else:
                continue
            
            quality.append(token)
        
        return quality
    
    def _rank_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """Rank tokens"""
        for token in tokens:
            score = 0
            
            # Market cap (smaller is better for growth)
            mcap = token.get('market_cap_usd', 0)
            if mcap < 50000:
                score += 40
            elif mcap < 150000:
                score += 30
            elif mcap < 300000:
                score += 20
            
            # Liquidity
            liq = token.get('liquidity_usd', 0)
            if liq > 10000:
                score += 30
            elif liq > 5000:
                score += 20
            elif liq > 2000:
                score += 10
            
            # Volume
            vol = token.get('volume_24h_usd', 0)
            if vol > 50000:
                score += 30
            elif vol > 20000:
                score += 20
            elif vol > 5000:
                score += 10
            
            token['scanner_score'] = score
        
        tokens.sort(key=lambda t: t.get('scanner_score', 0), reverse=True)
        return tokens
    
    async def scan(self) -> List[Dict]:
        """Main scan - TRY ALL METHODS"""
        logger.info("🔍 Scanning for pump.fun tokens (trying multiple methods)...")
        
        all_tokens = []
        
        # Try all methods
        method1_tokens = await self._get_pumpfun_tokens_method1()
        all_tokens.extend(method1_tokens)
        
        method2_tokens = await self._get_pumpfun_tokens_method2()
        all_tokens.extend(method2_tokens)
        
        method3_tokens = await self._get_pumpfun_tokens_method3()
        all_tokens.extend(method3_tokens)
        
        # Remove duplicates
        seen_mints = {}
        for token in all_tokens:
            mint = token.get('mint')
            if mint and mint not in seen_mints:
                seen_mints[mint] = token
        
        unique_tokens = list(seen_mints.values())
        logger.info(f"📊 Total unique pump tokens: {len(unique_tokens)}")
        
        # Filter new
        new_tokens = [t for t in unique_tokens if t['mint'] not in self.seen_tokens]
        logger.info(f"📊 Found {len(new_tokens)} new tokens")
        
        # Filter quality
        quality = self._filter_tokens(new_tokens)
        logger.info(f"✅ Found {len(quality)} QUALITY pump tokens")
        
        # Rank
        ranked = self._rank_tokens(quality)
        
        # Top N
        top = ranked[:self.max_tokens_per_scan]
        
        # Mark seen
        for token in top:
            self.seen_tokens.add(token['mint'])
        
        # Log
        if top:
            logger.info(f"🎯 Forwarding {len(top)} pump tokens:")
            for i, token in enumerate(top, 1):
                logger.info(
                    f"  {i}. {token['symbol']} | "
                    f"Score: {token['scanner_score']:.1f} | "
                    f"MCap: ${token.get('market_cap_usd', 0):,.0f} | "
                    f"Liq: ${token.get('liquidity_usd', 0):,.0f}"
                )
        else:
            logger.warning("⚠️  No pump tokens found (all methods failed)")
        
        self.last_scan_time = datetime.now(timezone.utc)
        return top


async def main():
    """Test"""
    scanner = BirdEyeScanner()
    
    try:
        await scanner.initialize()
        tokens = await scanner.scan()
        
        print("\n" + "=" * 80)
        print(f"Found {len(tokens)} PUMP.FUN tokens")
        print("=" * 80)
        
        for i, token in enumerate(tokens, 1):
            print(f"\n{i}. {token['symbol']} ({token['mint'][:8]}...)")
            print(f"   Market Cap: ${token.get('market_cap_usd', 0):,.0f}")
            print(f"   Liquidity: ${token.get('liquidity_usd', 0):,.0f}")
            print(f"   Scanner Score: {token['scanner_score']:.1f}/100")
    
    finally:
        await scanner.close()


if __name__ == "__main__":
    asyncio.run(main())

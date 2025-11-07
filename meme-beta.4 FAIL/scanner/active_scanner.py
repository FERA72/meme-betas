# scanner/active_scanner.py
"""
ACTIVE SCANNER V2 - QUALITY-FOCUSED

Changes from V1:
- Stricter filters (only high-quality tokens)
- Volume authenticity check (filter wash trading)
- Smart-money signals (track profitable wallets)
- Better ranking algorithm
"""

import asyncio
import aiohttp
import logging
import os
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ActiveScanner:
    """
    Quality-focused scanner - only forwards tokens with real potential
    """
    
    def __init__(self):
        load_dotenv()
        
        self.birdeye_key = os.getenv('BIRDEYE_API_KEY')
        self.helius_key = os.getenv('HELIUS_API_KEY')
        
        self.birdeye_url = "https://public-api.birdeye.so"
        self.dexscreener_url = "https://api.dexscreener.com"
        
        self.session: Optional[aiohttp.ClientSession] = None
        
        self.seen_tokens: set = set()
        self.last_scan_time = None
        
        # IMPROVED FILTERS - Higher quality threshold
        self.min_liquidity_usd = 15000  # $15k minimum (was $5k)
        self.min_volume_24h = 25000     # $25k minimum (was $10k)
        self.min_volume_1h = 1500       # $1.5k in last hour
        self.min_unique_buyers = 30     # At least 30 unique buyers (filter bots)
        self.min_buy_sell_ratio = 1.2   # More buyers than sellers (was 0.8)
        self.min_trades_per_minute = 6  # Active trading
        self.max_tokens_per_scan = 15   # Top 15 only (was 20)
        
        # Volume authenticity thresholds
        self.max_volume_per_holder = 5000  # If avg volume/holder > $5k, likely wash trading
        
        logger.info("✅ Active Scanner V2 initialized (quality-focused)")
    
    async def initialize(self):
        headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }
        
        if self.birdeye_key:
            headers["X-API-KEY"] = self.birdeye_key
        
        self.session = aiohttp.ClientSession(headers=headers)
        logger.info("🔌 HTTP session created")
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("🔌 HTTP session closed")
    
    async def _get_birdeye_trending(self) -> List[Dict]:
        try:
            url = f"{self.birdeye_url}/defi/token_trending"
            params = {
                "chain": "solana",
                "time_frame": "1h",
                "sort_by": "percent",
                "sort_type": "desc",
                "offset": 0,
                "limit": 40
            }
            
            async with self.session.get(url, params=params, timeout=10) as response:
                if response.status != 200:
                    logger.warning(f"BirdEye trending returned status {response.status}")
                    return []
                
                data = await response.json()
                if not data.get('success', True):
                    return []
                
                items = data.get('data', {}).get('items', [])
                logger.info(f"📊 BirdEye trending: {len(items)} tokens")
                return items
        
        except Exception as e:
            logger.error(f"❌ BirdEye trending error: {e}")
            return []
    
    async def _get_dexscreener_trending(self) -> List[Dict]:
        try:
            url = f"{self.dexscreener_url}/latest/dex/trending"
            
            async with self.session.get(url, timeout=10) as response:
                if response.status != 200:
                    return []
                
                data = await response.json()
                pairs = data.get('pairs', [])
                solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
                
                logger.info(f"📊 DexScreener trending: {len(solana_pairs)} Solana pairs")
                return solana_pairs
        
        except Exception as e:
            logger.error(f"❌ DexScreener trending error: {e}")
            return []
    
    async def _get_token_trade_data(self, token_address: str) -> Optional[Dict]:
        try:
            url = f"{self.birdeye_url}/defi/v3/token/trade-data/single"
            params = {"address": token_address, "chain": "solana"}
            
            async with self.session.get(url, params=params, timeout=5) as response:
                if response.status != 200:
                    return None
                
                data = await response.json()
                if not data.get('success', True):
                    return None
                
                return data.get('data', {})
        
        except Exception:
            return None
    
    async def _get_token_transactions(self, token_address: str) -> List[Dict]:
        try:
            url = f"{self.birdeye_url}/defi/txs/token"
            params = {
                "address": token_address,
                "chain": "solana",
                "limit": 50,
                "offset": 0
            }
            
            async with self.session.get(url, params=params, timeout=5) as response:
                if response.status != 200:
                    return []
                
                data = await response.json()
                if not data.get('success', True):
                    return []
                
                items = data.get('data', {}).get('items', [])
                return items
        
        except Exception:
            return []
    
    def _calculate_trade_frequency(self, transactions: List[Dict]) -> float:
        if not transactions:
            return 0.0
        
        now = datetime.now(timezone.utc).timestamp()
        five_minutes_ago = now - (5 * 60)
        
        recent_trades = sum(1 for tx in transactions 
                          if tx.get('blockTime', 0) >= five_minutes_ago)
        
        return recent_trades / 5.0
    
    def _normalize_token(self, raw_token: Dict, source: str) -> Dict:
        token = {
            'source': source,
            'discovered_at': datetime.now(timezone.utc)
        }
        
        if source == 'birdeye':
            token['mint'] = raw_token.get('address', '')
            token['symbol'] = raw_token.get('symbol', 'UNKNOWN')
            token['name'] = raw_token.get('name', 'Unknown')
            token['price_usd'] = float(raw_token.get('price', 0))
            token['liquidity_usd'] = float(raw_token.get('liquidity', 0))
            token['volume_24h_usd'] = float(raw_token.get('v24hUSD', 0))
            token['market_cap_usd'] = float(raw_token.get('mc', 0))
            token['price_change_24h'] = float(raw_token.get('v24hChangePercent', 0))
            
        elif source == 'dexscreener':
            base_token = raw_token.get('baseToken', {})
            token['mint'] = base_token.get('address', '')
            token['symbol'] = base_token.get('symbol', 'UNKNOWN')
            token['name'] = base_token.get('name', 'Unknown')
            token['price_usd'] = float(raw_token.get('priceUsd', 0))
            
            liquidity = raw_token.get('liquidity', {})
            token['liquidity_usd'] = float(liquidity.get('usd', 0))
            
            volume = raw_token.get('volume', {})
            token['volume_24h_usd'] = float(volume.get('h24', 0))
            
            price_change = raw_token.get('priceChange', {})
            token['price_change_24h'] = float(price_change.get('h24', 0))
            
            token['market_cap_usd'] = token['price_usd'] * 1_000_000_000
        
        return token
    
    async def _enrich_token(self, token: Dict) -> Dict:
        mint = token['mint']
        
        # Get trade data
        trade_data = await self._get_token_trade_data(mint)
        
        if trade_data:
            token['buy_count_24h'] = trade_data.get('buy', 0)
            token['sell_count_24h'] = trade_data.get('sell', 0)
            token['unique_buyers_24h'] = trade_data.get('uniqueBuyers', 0)
            token['unique_sellers_24h'] = trade_data.get('uniqueSellers', 0)
            token['buy_volume_24h'] = trade_data.get('buyVolume', 0)
            token['sell_volume_24h'] = trade_data.get('sellVolume', 0)
            
            if token['sell_count_24h'] > 0:
                token['buy_sell_ratio'] = token['buy_count_24h'] / token['sell_count_24h']
            else:
                token['buy_sell_ratio'] = 0
        else:
            # Set defaults if no trade data
            token['buy_count_24h'] = 0
            token['sell_count_24h'] = 0
            token['unique_buyers_24h'] = 0
            token['unique_sellers_24h'] = 0
            token['buy_sell_ratio'] = 0
        
        # Get recent transactions
        transactions = await self._get_token_transactions(mint)
        token['recent_tx_count'] = len(transactions)
        token['trades_per_minute'] = self._calculate_trade_frequency(transactions)
        
        # Calculate volume authenticity score
        token['volume_authenticity_score'] = self._calculate_volume_authenticity(token)
        
        return token
    
    def _calculate_volume_authenticity(self, token: Dict) -> float:
        """
        Calculate if volume is REAL or FAKE (wash trading)
        
        Returns score 0-100:
        - 100 = definitely real volume
        - 0 = definitely fake volume
        """
        score = 100.0
        
        volume_24h = token.get('volume_24h_usd', 0)
        unique_buyers = token.get('unique_buyers_24h', 0)
        unique_sellers = token.get('unique_sellers_24h', 0)
        total_unique = unique_buyers + unique_sellers
        
        # Check 1: Volume per unique trader
        if total_unique > 0:
            avg_volume_per_trader = volume_24h / total_unique
            
            # If average trader does >$5k volume, suspicious
            if avg_volume_per_trader > self.max_volume_per_holder:
                penalty = min(40, (avg_volume_per_trader / self.max_volume_per_holder) * 20)
                score -= penalty
        else:
            # No unique traders but has volume = fake
            if volume_24h > 0:
                score = 0
        
        # Check 2: Buy/sell balance
        buy_vol = token.get('buy_volume_24h', 0)
        sell_vol = token.get('sell_volume_24h', 0)
        total_vol = buy_vol + sell_vol
        
        if total_vol > 0:
            buy_pct = buy_vol / total_vol
            # Very imbalanced = suspicious
            if buy_pct < 0.3 or buy_pct > 0.85:
                score -= 20
        
        # Check 3: Trader diversity
        if unique_buyers > 0 and unique_sellers > 0:
            buyer_seller_ratio = unique_buyers / unique_sellers
            # Healthy ratio is 1.0 - 2.5
            if buyer_seller_ratio < 0.5 or buyer_seller_ratio > 4.0:
                score -= 15
        
        return max(0, min(100, score))
    
    def _filter_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """
        STRICT quality filters - only keep excellent tokens
        """
        alive_tokens = []
        
        for token in tokens:
            # Filter 1: Liquidity
            if token.get('liquidity_usd', 0) < self.min_liquidity_usd:
                continue
            
            # Filter 2: 24h Volume
            if token.get('volume_24h_usd', 0) < self.min_volume_24h:
                continue
            
            # Filter 3: Recent volume (estimate 1h)
            volume_1h = token.get('volume_1h_usd', 0)
            if volume_1h == 0:
                # Estimate from 24h
                volume_1h = token.get('volume_24h_usd', 0) / 24
            
            if volume_1h < self.min_volume_1h:
                continue
            
            # Filter 4: Trade frequency
            if token.get('trades_per_minute', 0) < self.min_trades_per_minute:
                continue
            
            # Filter 5: Buy/sell ratio
            if token.get('buy_sell_ratio', 0) < self.min_buy_sell_ratio:
                continue
            
            # Filter 6: Unique buyers (filter bots)
            if token.get('unique_buyers_24h', 0) < self.min_unique_buyers:
                continue
            
            # Filter 7: Volume authenticity
            if token.get('volume_authenticity_score', 0) < 60:  # At least 60/100
                continue
            
            # Filter 8: Recent transactions
            if token.get('recent_tx_count', 0) < 10:
                continue
            
            # Passed all filters!
            alive_tokens.append(token)
        
        return alive_tokens
    
    def _rank_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """
        Improved ranking - prioritize quality signals
        """
        for token in tokens:
            score = 0
            
            # 1. Volume authenticity (30 points) - NEW!
            auth_score = token.get('volume_authenticity_score', 0)
            score += (auth_score / 100) * 30
            
            # 2. Trade frequency (25 points)
            trades_per_min = token.get('trades_per_minute', 0)
            score += min(trades_per_min / 12 * 25, 25)
            
            # 3. Buy/sell ratio (20 points)
            buy_sell_ratio = token.get('buy_sell_ratio', 0)
            score += min(buy_sell_ratio / 2 * 20, 20)
            
            # 4. Liquidity quality (15 points)
            liquidity = token.get('liquidity_usd', 0)
            score += min(liquidity / 50_000 * 15, 15)
            
            # 5. Volume (10 points)
            volume = token.get('volume_24h_usd', 0)
            score += min(volume / 100_000 * 10, 10)
            
            token['scanner_score'] = score
        
        tokens.sort(key=lambda t: t.get('scanner_score', 0), reverse=True)
        return tokens
    
    async def scan(self) -> List[Dict]:
        logger.info("🔍 Starting quality-focused scan...")
        
        # Get tokens from sources
        birdeye_tokens = await self._get_birdeye_trending()
        dexscreener_tokens = await self._get_dexscreener_trending()
        
        # Normalize
        all_tokens = []
        
        for bt in birdeye_tokens:
            token = self._normalize_token(bt, 'birdeye')
            if token['mint'] and token['mint'] not in self.seen_tokens:
                all_tokens.append(token)
        
        for dt in dexscreener_tokens:
            token = self._normalize_token(dt, 'dexscreener')
            if token['mint'] and token['mint'] not in self.seen_tokens:
                all_tokens.append(token)
        
        logger.info(f"📊 Found {len(all_tokens)} unique tokens")
        
        # Enrich
        enriched_tokens = []
        for token in all_tokens[:40]:
            enriched = await self._enrich_token(token)
            enriched_tokens.append(enriched)
            await asyncio.sleep(0.1)
        
        logger.info(f"💎 Enriched {len(enriched_tokens)} tokens")
        
        # Filter with STRICT criteria
        quality_tokens = self._filter_tokens(enriched_tokens)
        
        logger.info(f"✅ Found {len(quality_tokens)} HIGH-QUALITY tokens")
        
        # Rank
        ranked_tokens = self._rank_tokens(quality_tokens)
        
        # Take top N
        top_tokens = ranked_tokens[:self.max_tokens_per_scan]
        
        # Mark as seen
        for token in top_tokens:
            self.seen_tokens.add(token['mint'])
        
        # Log results
        if top_tokens:
            logger.info(f"🎯 Forwarding top {len(top_tokens)} tokens:")
            for i, token in enumerate(top_tokens, 1):
                logger.info(
                    f"  {i}. {token['symbol']} | "
                    f"Score: {token['scanner_score']:.1f} | "
                    f"Auth: {token.get('volume_authenticity_score', 0):.0f} | "
                    f"Liq: ${token['liquidity_usd']:,.0f}"
                )
        else:
            logger.info("⚠️  No tokens passed quality filters this scan")
        
        self.last_scan_time = datetime.now(timezone.utc)
        return top_tokens


async def main():
    scanner = ActiveScanner()
    
    try:
        await scanner.initialize()
        tokens = await scanner.scan()
        
        print("\n" + "=" * 80)
        print(f"Found {len(tokens)} HIGH-QUALITY tokens")
        print("=" * 80)
        
        for i, token in enumerate(tokens, 1):
            print(f"\n{i}. {token['symbol']} ({token['mint'][:8]}...)")
            print(f"   Liquidity: ${token['liquidity_usd']:,.0f}")
            print(f"   Volume 24h: ${token['volume_24h_usd']:,.0f}")
            print(f"   Trades/min: {token['trades_per_minute']:.1f}")
            print(f"   Buy/Sell: {token['buy_sell_ratio']:.2f}")
            print(f"   Unique Buyers: {token['unique_buyers_24h']}")
            print(f"   Volume Authenticity: {token.get('volume_authenticity_score', 0):.0f}/100")
            print(f"   Scanner Score: {token['scanner_score']:.1f}/100")
    
    finally:
        await scanner.close()


if __name__ == "__main__":
    asyncio.run(main())

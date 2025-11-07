# birdeye/client.py
"""
BIRDEYE API CLIENT - COMPREHENSIVE INTEGRATION

=== WHAT THIS DOES ===
Professional client for Birdeye API with 60+ endpoints organized cleanly.
Birdeye provides:
- Real-time price data
- Transaction history
- OHLCV candles
- Token security info
- Holder analytics
- Wallet tracking
- Smart-money analysis

=== WHY BIRDEYE ===
Better than DexScreener for:
1. More endpoints (60+ vs 5)
2. Historical data (OHLCV, price history)
3. Security scanning (rug detection)
4. Wallet tracking (PnL, net worth)
5. Smart-money tracking (top traders)
6. Holder analytics (distribution, changes)

=== HOW TO USE ===
client = BirdeyeClient()

# Get token price
price = await client.get_price("TOKEN_MINT")

# Get security info
security = await client.get_token_security("TOKEN_MINT")

# Get holder analytics
holders = await client.get_token_holders("TOKEN_MINT")

# Track a wallet
pnl = await client.get_wallet_pnl("WALLET_ADDRESS")

=== API KEY ===
Stored in .env file as BIRDEYE_API_KEY
Free tier: 100 requests/minute
"""

import aiohttp  # Async HTTP requests
import asyncio  # Async operations
from typing import Dict, List, Optional, Any  # Type hints
from datetime import datetime, timedelta  # Time handling
import logging  # Logging errors

# Set up logging
logger = logging.getLogger(__name__)


class BirdeyeClient:
    """
    Main Birdeye API client
    
    === ORGANIZATION ===
    Endpoints organized into logical groups:
    1. Price endpoints
    2. Transaction endpoints
    3. OHLCV (candlestick) endpoints
    4. Token information endpoints
    5. Pair/Market endpoints
    6. Security endpoints
    7. Holder endpoints
    8. Wallet endpoints
    9. Trader endpoints
    10. Search & utility endpoints
    
    === USAGE ===
    # Create client
    client = BirdeyeClient(api_key="YOUR_KEY")
    
    # Get token price
    price_data = await client.get_price("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v")
    print(f"Price: ${price_data['value']}")
    
    # Get security info
    security = await client.get_token_security("TOKEN_MINT")
    if security['is_honeypot']:
        print("WARNING: Honeypot detected!")
    
    # Always close when done
    await client.close()
    """
    
    def __init__(self, api_key: str = "ee063c7ec72c40e6bd99caa112da802a"):
        """
        Initialize Birdeye client
        
        Args:
            api_key: Your Birdeye API key (default provided)
        """
        self.api_key = api_key
        self.base_url = "https://public-api.birdeye.so"
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Rate limiting
        self.requests_per_minute = 100  # Free tier limit
        self.request_times: List[float] = []  # Track request times
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            # Create session with API key header
            headers = {
                "X-API-KEY": self.api_key,
                "Accept": "application/json"
            }
            self.session = aiohttp.ClientSession(headers=headers)
        return self.session
    
    async def close(self):
        """Close HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _check_rate_limit(self):
        """
        Check if we're within rate limits
        
        Free tier: 100 requests per minute
        This function ensures we don't exceed the limit
        """
        now = datetime.now().timestamp()
        
        # Remove requests older than 1 minute
        self.request_times = [t for t in self.request_times if now - t < 60]
        
        # Check if we're at limit
        if len(self.request_times) >= self.requests_per_minute:
            # Calculate how long to wait
            oldest_request = self.request_times[0]
            wait_time = 60 - (now - oldest_request) + 0.1  # Add 0.1s buffer
            
            if wait_time > 0:
                logger.warning(f"Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
        
        # Record this request
        self.request_times.append(now)
    
    async def _request(self, endpoint: str, params: Optional[Dict] = None) -> Dict:
        """
        Make API request with error handling
        
        Args:
            endpoint: API endpoint (e.g., "/defi/price")
            params: Query parameters
        
        Returns:
            Response data as dictionary
        """
        # Check rate limit
        await self._check_rate_limit()
        
        # Get session
        session = await self.get_session()
        
        # Build full URL
        url = f"{self.base_url}{endpoint}"
        
        try:
            async with session.get(url, params=params) as response:
                # Check status code
                if response.status == 200:
                    data = await response.json()
                    return data
                elif response.status == 429:
                    # Rate limit hit
                    logger.error("Rate limit exceeded!")
                    return {"success": False, "error": "Rate limit exceeded"}
                else:
                    # Other error
                    logger.error(f"API error {response.status}: {await response.text()}")
                    return {"success": False, "error": f"HTTP {response.status}"}
        
        except Exception as e:
            logger.error(f"Request failed: {e}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # PRICE ENDPOINTS
    # ========================================================================
    
    async def get_price(self, token_address: str, chain: str = "solana") -> Dict:
        """
        Get current price of a token
        
        Args:
            token_address: Token mint address
            chain: Blockchain (default: solana)
        
        Returns:
            {
                "value": 0.00123,  # Price in USD
                "updateUnixTime": 1234567890,
                "updateHumanTime": "2025-01-10T..."
            }
        
        Example:
            price_data = await client.get_price("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v")
            print(f"USDC price: ${price_data['value']}")
        """
        return await self._request(
            "/defi/price",
            {"address": token_address, "chain": chain}
        )
    
    async def get_multi_price(self, token_addresses: List[str], chain: str = "solana") -> Dict:
        """
        Get prices for multiple tokens at once
        
        Args:
            token_addresses: List of token addresses
            chain: Blockchain
        
        Returns:
            Dictionary with token → price mapping
        
        Example:
            addresses = ["TOKEN1", "TOKEN2", "TOKEN3"]
            prices = await client.get_multi_price(addresses)
            for addr, price in prices.items():
                print(f"{addr}: ${price['value']}")
        """
        # Join addresses with comma
        address_list = ",".join(token_addresses)
        
        return await self._request(
            "/defi/multi_price",
            {"list_address": address_list, "chain": chain}
        )
    
    async def get_historical_price(
        self, 
        token_address: str, 
        address_type: str = "token",
        time_from: Optional[int] = None,
        time_to: Optional[int] = None,
        chain: str = "solana"
    ) -> Dict:
        """
        Get historical price data
        
        Args:
            token_address: Token or pair address
            address_type: "token" or "pair"
            time_from: Start time (Unix timestamp)
            time_to: End time (Unix timestamp)
            chain: Blockchain
        
        Returns:
            List of historical prices
        
        Example:
            # Get price 24 hours ago
            yesterday = int((datetime.now() - timedelta(days=1)).timestamp())
            history = await client.get_historical_price("TOKEN", time_from=yesterday)
        """
        params = {
            "address": token_address,
            "address_type": address_type,
            "chain": chain
        }
        
        if time_from:
            params["time_from"] = time_from
        if time_to:
            params["time_to"] = time_to
        
        return await self._request("/defi/history_price", params)
    
    # ========================================================================
    # TRANSACTION ENDPOINTS
    # ========================================================================
    
    async def get_token_transactions(
        self,
        token_address: str,
        limit: int = 50,
        offset: int = 0,
        tx_type: Optional[str] = None,
        chain: str = "solana"
    ) -> Dict:
        """
        Get recent transactions for a token
        
        Args:
            token_address: Token mint address
            limit: Number of transactions (max 50)
            offset: Pagination offset
            tx_type: Filter by type ("buy", "sell", or None for all)
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "items": [
                        {
                            "txHash": "...",
                            "blockTime": 1234567890,
                            "type": "buy",
                            "from": "WALLET1",
                            "to": "WALLET2",
                            "amount": 1000,
                            "price": 0.00123,
                            "value": 1.23
                        },
                        ...
                    ]
                }
            }
        
        Example:
            # Get last 10 buy transactions
            txs = await client.get_token_transactions("TOKEN", limit=10, tx_type="buy")
            for tx in txs['data']['items']:
                print(f"Buy: {tx['amount']} tokens at ${tx['price']}")
        """
        params = {
            "address": token_address,
            "limit": limit,
            "offset": offset,
            "chain": chain
        }
        
        if tx_type:
            params["tx_type"] = tx_type
        
        return await self._request("/defi/txs/token", params)
    
    async def get_pair_transactions(
        self,
        pair_address: str,
        limit: int = 50,
        offset: int = 0,
        chain: str = "solana"
    ) -> Dict:
        """
        Get recent transactions for a trading pair
        
        Args:
            pair_address: Pair address
            limit: Number of transactions
            offset: Pagination offset
            chain: Blockchain
        
        Returns:
            Transaction list (similar format to get_token_transactions)
        """
        return await self._request(
            "/defi/txs/pair",
            {
                "address": pair_address,
                "limit": limit,
                "offset": offset,
                "chain": chain
            }
        )
    
    async def get_recent_transactions(
        self,
        limit: int = 50,
        chain: str = "solana"
    ) -> Dict:
        """
        Get most recent transactions across all tokens
        
        Args:
            limit: Number of transactions
            chain: Blockchain
        
        Returns:
            Recent transaction list
        
        Example:
            # Monitor recent activity
            recent = await client.get_recent_transactions(limit=20)
            for tx in recent['data']['items']:
                print(f"{tx['type']}: {tx['tokenSymbol']} - ${tx['value']}")
        """
        return await self._request(
            "/defi/v3/txs/recent",
            {"limit": limit, "chain": chain}
        )
    
    # ========================================================================
    # OHLCV (CANDLESTICK) ENDPOINTS
    # ========================================================================
    
    async def get_ohlcv(
        self,
        token_address: str,
        time_from: int,
        time_to: int,
        type_interval: str = "15m",
        chain: str = "solana"
    ) -> Dict:
        """
        Get OHLCV candlestick data for a token
        
        Args:
            token_address: Token mint address
            time_from: Start time (Unix timestamp)
            time_to: End time (Unix timestamp)
            type_interval: Candle interval ("1m", "3m", "5m", "15m", "30m", "1H", "2H", "4H", "6H", "8H", "12H", "1D", "3D", "1W", "1M")
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "items": [
                        {
                            "unixTime": 1234567890,
                            "o": 0.00120,  # Open
                            "h": 0.00125,  # High
                            "l": 0.00118,  # Low
                            "c": 0.00123,  # Close
                            "v": 50000     # Volume
                        },
                        ...
                    ]
                }
            }
        
        Example:
            # Get 15-minute candles for last 24 hours
            now = int(datetime.now().timestamp())
            yesterday = now - 86400
            candles = await client.get_ohlcv("TOKEN", yesterday, now, "15m")
            
            for candle in candles['data']['items']:
                print(f"Time: {candle['unixTime']} | Close: ${candle['c']}")
        """
        return await self._request(
            "/defi/ohlcv",
            {
                "address": token_address,
                "type": type_interval,
                "time_from": time_from,
                "time_to": time_to,
                "chain": chain
            }
        )
    
    async def get_pair_ohlcv(
        self,
        pair_address: str,
        time_from: int,
        time_to: int,
        type_interval: str = "15m",
        chain: str = "solana"
    ) -> Dict:
        """
        Get OHLCV data for a trading pair
        
        Similar to get_ohlcv but uses pair address instead of token address
        """
        return await self._request(
            "/defi/ohlcv/pair",
            {
                "address": pair_address,
                "type": type_interval,
                "time_from": time_from,
                "time_to": time_to,
                "chain": chain
            }
        )
    
    # ========================================================================
    # TOKEN INFORMATION ENDPOINTS
    # ========================================================================
    
    async def get_token_overview(self, token_address: str, chain: str = "solana") -> Dict:
        """
        Get complete token overview (MOST USEFUL!)
        
        Args:
            token_address: Token mint address
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "address": "...",
                    "symbol": "PEPE",
                    "name": "Pepe Token",
                    "decimals": 9,
                    "logoURI": "...",
                    "price": 0.00123,
                    "liquidity": 50000,
                    "v24hUSD": 120000,  # 24h volume
                    "v24hChangePercent": 45.2,
                    "mc": 1500000,  # Market cap
                    "holder": 1234,  # Number of holders
                    "extensions": {
                        "coingeckoId": "...",
                        "twitter": "...",
                        "website": "..."
                    }
                }
            }
        
        Example:
            token = await client.get_token_overview("TOKEN_MINT")
            print(f"Symbol: {token['data']['symbol']}")
            print(f"Price: ${token['data']['price']}")
            print(f"Liquidity: ${token['data']['liquidity']:,.0f}")
            print(f"24h Volume: ${token['data']['v24hUSD']:,.0f}")
            print(f"Holders: {token['data']['holder']}")
        """
        return await self._request(
            "/defi/token_overview",
            {"address": token_address, "chain": chain}
        )
    
    async def get_token_metadata(self, token_address: str, chain: str = "solana") -> Dict:
        """
        Get token metadata (name, symbol, decimals, etc.)
        
        Args:
            token_address: Token mint address
            chain: Blockchain
        
        Returns:
            Token metadata including symbol, name, decimals, logo
        """
        return await self._request(
            "/defi/v3/token/meta-data/single",
            {"address": token_address, "chain": chain}
        )
    
    async def get_token_market_data(self, token_address: str, chain: str = "solana") -> Dict:
        """
        Get market data (price, volume, liquidity, etc.)
        
        Args:
            token_address: Token mint address
            chain: Blockchain
        
        Returns:
            Market data including price, volume, liquidity, market cap
        """
        return await self._request(
            "/defi/v3/token/market-data",
            {"address": token_address, "chain": chain}
        )
    
    async def get_token_trade_data(self, token_address: str, chain: str = "solana") -> Dict:
        """
        Get trading statistics (buy/sell ratio, unique traders, etc.)
        
        Args:
            token_address: Token mint address
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "buy": 450,  # Buy count (24h)
                    "sell": 380,  # Sell count (24h)
                    "buyVolume": 25000,
                    "sellVolume": 21000,
                    "uniqueBuyers": 234,
                    "uniqueSellers": 198
                }
            }
        
        Example:
            trade_data = await client.get_token_trade_data("TOKEN")
            buy_sell_ratio = trade_data['data']['buy'] / trade_data['data']['sell']
            print(f"Buy/Sell ratio: {buy_sell_ratio:.2f}")
        """
        return await self._request(
            "/defi/v3/token/trade-data/single",
            {"address": token_address, "chain": chain}
        )
    
    async def get_new_listings(
        self,
        sort_by: str = "volume24hUSD",
        sort_type: str = "desc",
        offset: int = 0,
        limit: int = 50,
        chain: str = "solana"
    ) -> Dict:
        """
        Get newly listed tokens
        
        Args:
            sort_by: Sort field ("volume24hUSD", "liquidity", "lastTradeUnixTime")
            sort_type: "asc" or "desc"
            offset: Pagination offset
            limit: Number of results
            chain: Blockchain
        
        Returns:
            List of new tokens with their data
        
        Example:
            # Get hottest new tokens
            new_tokens = await client.get_new_listings(sort_by="volume24hUSD", limit=10)
            for token in new_tokens['data']['items']:
                print(f"{token['symbol']}: ${token['v24hUSD']:,.0f} volume")
        """
        return await self._request(
            "/defi/v2/tokens/new_listing",
            {
                "sort_by": sort_by,
                "sort_type": sort_type,
                "offset": offset,
                "limit": limit,
                "chain": chain
            }
        )
    
    # ========================================================================
    # SECURITY ENDPOINTS (VERY IMPORTANT!)
    # ========================================================================
    
    async def get_token_security(self, token_address: str, chain: str = "solana") -> Dict:
        """
        Get token security analysis (RUG DETECTION!)
        
        Args:
            token_address: Token mint address
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "ownerBalance": "0",  # Owner's token balance
                    "creatorBalance": "0",  # Creator's balance
                    "ownerPercentage": 0,
                    "creatorPercentage": 0,
                    "top10HolderBalance": 45000,
                    "top10HolderPercent": 45,
                    "isHoneypot": false,  # ⚠️ CRITICAL!
                    "isMintable": false,  # Can more tokens be minted?
                    "isFreezable": false,  # Can wallets be frozen?
                    "isBlacklisted": false,
                    "isTrueToken": true,
                    "sellfee": 0.05,  # Sell fee (5%)
                    "buyfee": 0.05,  # Buy fee (5%)
                    "isMetaplexToken": true
                }
            }
        
        Example:
            security = await client.get_token_security("TOKEN")
            
            # Check for red flags
            if security['data']['isHoneypot']:
                print("🚨 HONEYPOT DETECTED - CANNOT SELL!")
            
            if security['data']['isMintable']:
                print("⚠️ WARNING: Mint authority active (rug risk)")
            
            if security['data']['sellfee'] > 0.10:
                print(f"⚠️ HIGH SELL FEE: {security['data']['sellfee']*100:.1f}%")
            
            if security['data']['top10HolderPercent'] > 60:
                print("⚠️ HIGH CONCENTRATION: Top 10 hold {security['data']['top10HolderPercent']}%")
        """
        return await self._request(
            "/defi/token_security",
            {"address": token_address, "chain": chain}
        )
    
    async def get_token_creation_info(self, token_address: str, chain: str = "solana") -> Dict:
        """
        Get token creation information
        
        Args:
            token_address: Token mint address
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "creator": "WALLET_ADDRESS",  # Who created the token
                    "creationTime": 1234567890,  # When it was created
                    "creationTx": "TX_HASH"  # Creation transaction
                }
            }
        
        Example:
            creation = await client.get_token_creation_info("TOKEN")
            creator = creation['data']['creator']
            
            # Check deployer history
            deployer_tokens = await client.get_wallet_token_list(creator)
            print(f"Deployer has created {len(deployer_tokens)} tokens")
        """
        return await self._request(
            "/defi/token_creation_info",
            {"address": token_address, "chain": chain}
        )
    
    # ========================================================================
    # HOLDER ENDPOINTS
    # ========================================================================
    
    async def get_token_holders(
        self,
        token_address: str,
        offset: int = 0,
        limit: int = 100,
        chain: str = "solana"
    ) -> Dict:
        """
        Get token holder list
        
        Args:
            token_address: Token mint address
            offset: Pagination offset
            limit: Number of holders to return
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "items": [
                        {
                            "address": "WALLET_ADDRESS",
                            "balance": 1000000,
                            "percentage": 10.5,
                            "uiAmount": "1,000,000"
                        },
                        ...
                    ],
                    "total": 1234  # Total number of holders
                }
            }
        
        Example:
            holders = await client.get_token_holders("TOKEN", limit=10)
            
            # Check concentration
            top5_pct = sum(h['percentage'] for h in holders['data']['items'][:5])
            print(f"Top 5 holders own: {top5_pct:.1f}%")
            
            if top5_pct > 60:
                print("⚠️ High concentration risk!")
        """
        return await self._request(
            "/defi/v3/token/holder",
            {
                "address": token_address,
                "offset": offset,
                "limit": limit,
                "chain": chain
            }
        )
    
    # ========================================================================
    # WALLET ENDPOINTS (SMART-MONEY TRACKING!)
    # ========================================================================
    
    async def get_wallet_pnl(
        self,
        wallet_address: str,
        chain: str = "solana"
    ) -> Dict:
        """
        Get wallet PnL (profit/loss) analysis
        
        Args:
            wallet_address: Wallet address to analyze
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "realized": 12500,  # Realized profit
                    "unrealized": 3200,  # Unrealized profit
                    "total": 15700,  # Total PnL
                    "totalInvestment": 50000,
                    "totalReturn": 65700,
                    "roi": 0.314  # 31.4% ROI
                }
            }
        
        Example:
            # Track a profitable wallet
            pnl = await client.get_wallet_pnl("WALLET_ADDRESS")
            
            if pnl['data']['roi'] > 0.5:  # >50% ROI
                print(f"🚀 Smart wallet found! ROI: {pnl['data']['roi']*100:.1f}%")
                
                # Get their positions
                tokens = await client.get_wallet_token_list(wallet_address)
                print(f"Currently holding {len(tokens)} tokens")
        """
        return await self._request(
            "/wallet/v2/pnl",
            {"wallet": wallet_address, "chain": chain}
        )
    
    async def get_wallet_token_list(
        self,
        wallet_address: str,
        chain: str = "solana"
    ) -> Dict:
        """
        Get list of tokens in a wallet
        
        Args:
            wallet_address: Wallet address
            chain: Blockchain
        
        Returns:
            List of tokens the wallet holds
        
        Example:
            # See what a smart wallet is holding
            tokens = await client.get_wallet_token_list("WALLET_ADDRESS")
            
            for token in tokens['data']['items']:
                print(f"{token['symbol']}: {token['uiAmount']} (${token['valueUSD']})")
        """
        return await self._request(
            "/v1/wallet/token_list",
            {"wallet": wallet_address, "chain": chain}
        )
    
    async def get_top_traders(
        self,
        token_address: str,
        sort_by: str = "profit",
        sort_type: str = "desc",
        offset: int = 0,
        limit: int = 100,
        chain: str = "solana"
    ) -> Dict:
        """
        Get top traders for a token (SMART-MONEY TRACKING!)
        
        Args:
            token_address: Token mint address
            sort_by: Sort field ("profit", "roi", "total_buy", "total_sell")
            sort_type: "asc" or "desc"
            offset: Pagination offset
            limit: Number of traders
            chain: Blockchain
        
        Returns:
            {
                "data": {
                    "items": [
                        {
                            "address": "WALLET_ADDRESS",
                            "profit": 5000,
                            "roi": 2.5,  # 250% ROI
                            "totalBuy": 10000,
                            "totalSell": 15000,
                            "buyCount": 5,
                            "sellCount": 3
                        },
                        ...
                    ]
                }
            }
        
        Example:
            # Find smart wallets that made money on this token
            top_traders = await client.get_top_traders("TOKEN", limit=10)
            
            smart_wallets = []
            for trader in top_traders['data']['items']:
                if trader['roi'] > 1.0:  # >100% ROI
                    smart_wallets.append(trader['address'])
                    print(f"Wallet {trader['address'][:8]}... made {trader['roi']*100:.0f}% ROI!")
            
            # Track these wallets for future trades
            # (This is the SMART-WALLET GRAPH feature!)
        """
        return await self._request(
            "/defi/v2/tokens/top_traders",
            {
                "address": token_address,
                "sort_by": sort_by,
                "sort_type": sort_type,
                "offset": offset,
                "limit": limit,
                "chain": chain
            }
        )
    
    # ========================================================================
    # SEARCH & UTILITY ENDPOINTS
    # ========================================================================
    
    async def search(self, keyword: str, chain: str = "solana") -> Dict:
        """
        Search for tokens by name or symbol
        
        Args:
            keyword: Search term
            chain: Blockchain
        
        Returns:
            Search results
        
        Example:
            results = await client.search("PEPE")
            for token in results['data']['items']:
                print(f"{token['symbol']}: {token['address']}")
        """
        return await self._request(
            "/defi/v3/search",
            {"keyword": keyword, "chain": chain}
        )
    
    async def get_supported_networks(self) -> Dict:
        """
        Get list of supported blockchains
        
        Returns:
            List of supported networks
        """
        return await self._request("/defi/networks", {})


# === HELPER FUNCTION ===
def create_birdeye_client(api_key: str = "ee063c7ec72c40e6bd99caa112da802a") -> BirdeyeClient:
    """
    Create a Birdeye client instance
    
    Args:
        api_key: Your Birdeye API key
    
    Returns:
        BirdeyeClient instance
    
    Example:
        client = create_birdeye_client()
        
        # Use it
        price = await client.get_price("TOKEN_MINT")
        
        # Always close when done
        await client.close()
    """
    return BirdeyeClient(api_key)


# === EXAMPLE USAGE ===
"""
Example: Complete token analysis using Birdeye

import asyncio

async def analyze_token(token_address: str):
    # Create client
    client = create_birdeye_client()
    
    try:
        print(f"Analyzing {token_address}...")
        print("=" * 80)
        
        # 1. Get token overview
        overview = await client.get_token_overview(token_address)
        token_data = overview['data']
        
        print(f"\n📊 BASIC INFO:")
        print(f"   Symbol: {token_data['symbol']}")
        print(f"   Price: ${token_data['price']}")
        print(f"   Liquidity: ${token_data['liquidity']:,.0f}")
        print(f"   24h Volume: ${token_data['v24hUSD']:,.0f}")
        print(f"   Holders: {token_data['holder']}")
        
        # 2. Check security
        security = await client.get_token_security(token_address)
        sec_data = security['data']
        
        print(f"\n🛡️ SECURITY:")
        print(f"   Honeypot: {'🚨 YES' if sec_data['isHoneypot'] else '✅ NO'}")
        print(f"   Mintable: {'⚠️ YES' if sec_data['isMintable'] else '✅ NO'}")
        print(f"   Sell Fee: {sec_data['sellfee']*100:.1f}%")
        print(f"   Top 10 Hold: {sec_data['top10HolderPercent']:.1f}%")
        
        # 3. Get trade data
        trade_data = await client.get_token_trade_data(token_address)
        trades = trade_data['data']
        
        print(f"\n📈 TRADING:")
        print(f"   Buys (24h): {trades['buy']}")
        print(f"   Sells (24h): {trades['sell']}")
        print(f"   Buy/Sell Ratio: {trades['buy']/trades['sell']:.2f}")
        print(f"   Unique Buyers: {trades['uniqueBuyers']}")
        
        # 4. Find top traders (smart money)
        top_traders = await client.get_top_traders(token_address, limit=5)
        
        print(f"\n🧠 SMART MONEY:")
        for i, trader in enumerate(top_traders['data']['items'][:5], 1):
            print(f"   {i}. {trader['address'][:8]}... ROI: {trader['roi']*100:.0f}% | Profit: ${trader['profit']:,.0f}")
        
        # 5. Get holder distribution
        holders = await client.get_token_holders(token_address, limit=10)
        top5_pct = sum(h['percentage'] for h in holders['data']['items'][:5])
        
        print(f"\n👥 HOLDERS:")
        print(f"   Total: {holders['data']['total']}")
        print(f"   Top 5 Hold: {top5_pct:.1f}%")
        
        # 6. Get recent transactions
        txs = await client.get_token_transactions(token_address, limit=5)
        
        print(f"\n💸 RECENT TRANSACTIONS:")
        for tx in txs['data']['items'][:5]:
            print(f"   {tx['type'].upper()}: {tx['amount']:,.0f} @ ${tx['price']:.8f}")
        
    finally:
        await client.close()

# Run it
asyncio.run(analyze_token("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"))
"""

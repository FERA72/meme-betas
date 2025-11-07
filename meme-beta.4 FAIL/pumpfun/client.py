# pumpfun/client.py
"""
PUMP.FUN API CLIENT - BONDING CURVE TOKENS

=== WHAT THIS DOES ===
Monitors Pump.fun for brand new tokens BEFORE they graduate to Raydium!

=== WHY PUMP.FUN ===
- Tokens start on a bonding curve (no pool yet)
- As people buy, price goes up the curve
- At ~$69k market cap, token "graduates" to Raydium
- We want to catch them EARLY on the curve!

=== BONDING CURVE EXPLAINED ===
Instead of AMM pools, Pump.fun uses a bonding curve:
- Start: Price = $0.000001
- Each buy pushes price up the curve
- Each sell pushes price down
- No liquidity pool needed!
- At 100% curve completion → Graduates to Raydium

=== STRATEGY ===
1. Monitor for NEW token creations on Pump.fun
2. Analyze bonding curve progress (0-100%)
3. Check buyer momentum (are people buying?)
4. Enter early (5-30% curve progress)
5. Exit before graduation OR ride it to Raydium

=== PUMP.FUN PROGRAM IDs ===
- Pump Program: 6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P
- Pump Global: 4wTV1YmiEkRvAtNtsSGPtUrqRYQMe5SKy2uB4Jjaxnjf
- Pump Event Authority: Ce6TQqeHC9p8KetsN6JsjHK7UTZk7nasjjnr7XxXp9F1

=== API ENDPOINTS ===
Pump.fun has no official API, so we use:
1. Helius to monitor program transactions
2. On-chain data for bonding curve state
3. Pump.fun website scraping (optional)
"""

import aiohttp  # Async HTTP
import asyncio  # Async operations
import json  # JSON parsing
from typing import Dict, List, Optional, Tuple  # Type hints
from datetime import datetime, timezone  # Time handling
import logging  # Logging
import base58  # For address encoding
import struct  # For binary data parsing

logger = logging.getLogger(__name__)

# === PUMP.FUN CONSTANTS ===
PUMP_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMP_GLOBAL = "4wTV1YmiEkRvAtNtsSGPtUrqRYQMe5SKy2uB4Jjaxnjf"
PUMP_EVENT_AUTHORITY = "Ce6TQqeHC9p8KetsN6JsjHK7UTZk7nasjjnr7XxXp9F1"
PUMP_FEE_RECIPIENT = "CebN5WGQ4jvEPvsVU4EoHEpgzq1VV7AbicfhtW4xC9iM"

# Bonding curve targets
BONDING_CURVE_TOTAL_SUPPLY = 1_000_000_000  # 1 billion tokens
BONDING_CURVE_TARGET_SOL = 85  # ~85 SOL to graduate (~$17k at $200/SOL)
BONDING_CURVE_TARGET_TOKENS = 800_000_000  # 800M tokens sold to graduate


class PumpFunClient:
    """
    Pump.fun client for monitoring bonding curve tokens
    
    === HOW TO USE ===
    client = PumpFunClient(helius_api_key="YOUR_KEY")
    
    # Get new tokens
    new_tokens = await client.get_new_tokens()
    
    # Analyze a token
    analysis = await client.analyze_token("TOKEN_MINT")
    
    # Always close when done
    await client.close()
    """
    
    def __init__(self, helius_api_key: str, rpc_url: Optional[str] = None):
        """
        Initialize Pump.fun client
        
        Args:
            helius_api_key: Your Helius API key
            rpc_url: Custom RPC URL (optional, defaults to Helius)
        """
        self.helius_key = helius_api_key
        
        # Use Helius RPC by default
        if rpc_url is None:
            self.rpc_url = f"https://mainnet.helius-rpc.com/?api-key={helius_api_key}"
        else:
            self.rpc_url = rpc_url
        
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Track seen tokens
        self.seen_tokens: set = set()
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create HTTP session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Close HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _rpc_call(self, method: str, params: List) -> Dict:
        """
        Make RPC call to Solana
        
        Args:
            method: RPC method name
            params: Parameters list
        
        Returns:
            Response data
        """
        session = await self.get_session()
        
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params
        }
        
        try:
            async with session.post(self.rpc_url, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('result', {})
                else:
                    logger.error(f"RPC error {response.status}")
                    return {}
        except Exception as e:
            logger.error(f"RPC call failed: {e}")
            return {}
    
    async def get_program_accounts(
        self,
        program_id: str,
        filters: Optional[List[Dict]] = None
    ) -> List[Dict]:
        """
        Get accounts owned by a program
        
        Args:
            program_id: Program address
            filters: Optional filters
        
        Returns:
            List of accounts
        """
        params = [
            program_id,
            {
                "encoding": "jsonParsed",
                "filters": filters or []
            }
        ]
        
        result = await self._rpc_call("getProgramAccounts", params)
        return result if isinstance(result, list) else []
    
    async def get_recent_signatures(
        self,
        address: str = PUMP_PROGRAM_ID,
        limit: int = 50
    ) -> List[Dict]:
        """
        Get recent transaction signatures for an address
        
        Args:
            address: Address to query (default: Pump.fun program)
            limit: Number of signatures
        
        Returns:
            List of signature info
        """
        params = [
            address,
            {"limit": limit}
        ]
        
        result = await self._rpc_call("getSignaturesForAddress", params)
        return result if isinstance(result, list) else []
    
    async def get_transaction(self, signature: str) -> Optional[Dict]:
        """
        Get transaction details
        
        Args:
            signature: Transaction signature
        
        Returns:
            Transaction data or None
        """
        params = [
            signature,
            {
                "encoding": "jsonParsed",
                "maxSupportedTransactionVersion": 0
            }
        ]
        
        result = await self._rpc_call("getTransaction", params)
        return result
    
    async def get_token_account_balance(self, token_account: str) -> float:
        """
        Get token account balance
        
        Args:
            token_account: Token account address
        
        Returns:
            Balance as float
        """
        params = [token_account]
        result = await self._rpc_call("getTokenAccountBalance", params)
        
        if result and 'value' in result:
            return float(result['value']['uiAmount'])
        return 0.0
    
    def extract_pump_tokens_from_tx(self, tx: Dict) -> List[Tuple[str, datetime]]:
        """
        Extract Pump.fun token creations from a transaction
        
        Args:
            tx: Transaction data
        
        Returns:
            List of (mint_address, timestamp) tuples
        
        What to look for:
        - Transaction calls Pump.fun program
        - Instruction is "create" or "initialize"
        - New token mint is created
        """
        tokens = []
        
        if not tx or 'meta' not in tx:
            return tokens
        
        # Get transaction timestamp
        block_time = tx.get('blockTime', 0)
        if block_time:
            timestamp = datetime.fromtimestamp(block_time, tz=timezone.utc)
        else:
            timestamp = datetime.now(timezone.utc)
        
        # Look through inner instructions for new mints
        meta = tx.get('meta', {})
        inner_instructions = meta.get('innerInstructions', [])
        
        for inner in inner_instructions:
            for instruction in inner.get('instructions', []):
                # Check if this is a token creation
                parsed = instruction.get('parsed', {})
                if parsed.get('type') == 'initializeMint':
                    # This is a new token mint!
                    info = parsed.get('info', {})
                    mint = info.get('mint')
                    
                    if mint and mint not in self.seen_tokens:
                        tokens.append((mint, timestamp))
                        self.seen_tokens.add(mint)
        
        # Also check main instructions
        transaction = tx.get('transaction', {})
        message = transaction.get('message', {})
        instructions = message.get('instructions', [])
        
        for instruction in instructions:
            # Check if program is Pump.fun
            program_id = instruction.get('programId')
            
            if program_id == PUMP_PROGRAM_ID:
                # This is a Pump.fun instruction
                # Try to extract mint from accounts
                accounts = instruction.get('accounts', [])
                if len(accounts) > 0:
                    # First account is usually the mint
                    mint = accounts[0]
                    if mint and mint not in self.seen_tokens:
                        tokens.append((mint, timestamp))
                        self.seen_tokens.add(mint)
        
        return tokens
    
    async def get_new_tokens(self, limit: int = 50) -> List[Dict]:
        """
        Get newly created tokens on Pump.fun
        
        Args:
            limit: Number of recent transactions to check
        
        Returns:
            List of token info dictionaries
        
        Example:
            new_tokens = await client.get_new_tokens(limit=20)
            
            for token in new_tokens:
                print(f"New token: {token['mint']}")
                print(f"  Created: {token['created_at']}")
                print(f"  Age: {token['age_seconds']}s")
        """
        # Get recent transactions
        signatures = await self.get_recent_signatures(PUMP_PROGRAM_ID, limit)
        
        new_tokens = []
        
        for sig_info in signatures:
            sig = sig_info.get('signature')
            
            if not sig:
                continue
            
            # Get full transaction
            tx = await self.get_transaction(sig)
            
            if not tx:
                continue
            
            # Extract tokens
            tokens = self.extract_pump_tokens_from_tx(tx)
            
            for mint, created_at in tokens:
                # Calculate age
                now = datetime.now(timezone.utc)
                age = (now - created_at).total_seconds()
                
                token_info = {
                    'mint': mint,
                    'created_at': created_at,
                    'age_seconds': age,
                    'age_minutes': age / 60.0,
                    'transaction_signature': sig,
                    'source': 'pumpfun'
                }
                
                new_tokens.append(token_info)
        
        return new_tokens
    
    async def get_bonding_curve_state(self, mint: str) -> Optional[Dict]:
        """
        Get bonding curve state for a token
        
        Args:
            mint: Token mint address
        
        Returns:
            {
                'mint': mint,
                'sol_collected': 45.5,  # SOL in bonding curve
                'tokens_sold': 600000000,  # Tokens sold
                'progress_pct': 65.0,  # % to graduation
                'price_sol': 0.0000000758,  # Current price in SOL
                'price_usd': 0.00001516,  # Current price in USD (assuming $200/SOL)
                'market_cap_usd': 15160,  # Current market cap
                'graduated': False,  # Has it graduated to Raydium?
                'buyer_count': 234,  # Number of unique buyers
                'holder_count': 189  # Number of current holders
            }
        
        NOTE: This is simplified - actual implementation would need to:
        1. Find the bonding curve account for this mint
        2. Parse the account data to get state
        3. Calculate metrics from the state
        """
        # TODO: Implement actual bonding curve state fetching
        # For now, return placeholder
        
        # Assume SOL = $200
        sol_price = 200
        
        # Placeholder state (you'll need to fetch real data)
        state = {
            'mint': mint,
            'sol_collected': 45.5,
            'tokens_sold': 600_000_000,
            'progress_pct': (45.5 / BONDING_CURVE_TARGET_SOL) * 100,
            'price_sol': 0.0000000758,
            'price_usd': 0.0000000758 * sol_price,
            'market_cap_usd': (0.0000000758 * sol_price) * BONDING_CURVE_TOTAL_SUPPLY,
            'graduated': False,
            'buyer_count': 234,
            'holder_count': 189
        }
        
        return state
    
    async def analyze_token(self, mint: str) -> Optional[Dict]:
        """
        Complete analysis of a Pump.fun token
        
        Args:
            mint: Token mint address
        
        Returns:
            Complete feature dictionary
        
        Features:
        - Bonding curve state (progress, price, SOL collected)
        - Buyer metrics (count, unique, momentum)
        - Holder distribution
        - Volume metrics
        - Age and timing
        """
        try:
            print(f"\n🎪 Analyzing Pump.fun token: {mint[:8]}...")
            
            # Get bonding curve state
            curve_state = await self.get_bonding_curve_state(mint)
            
            if not curve_state:
                print(f"   ❌ Could not fetch bonding curve state")
                return None
            
            # Extract key metrics
            progress = curve_state['progress_pct']
            price_usd = curve_state['price_usd']
            market_cap = curve_state['market_cap_usd']
            sol_collected = curve_state['sol_collected']
            
            print(f"   💰 Progress: {progress:.1f}% | MC: ${market_cap:,.0f}")
            print(f"   📊 SOL Collected: {sol_collected:.2f} / {BONDING_CURVE_TARGET_SOL}")
            
            # Check if too far along curve (>80% = risky)
            if progress > 80:
                print(f"   ⚠️  WARNING: {progress:.1f}% along curve (near graduation)")
            
            # Check if too early (<5% = not enough validation)
            if progress < 5:
                print(f"   ⚠️  WARNING: Only {progress:.1f}% along curve (very early)")
            
            # Get buyer count and momentum
            buyer_count = curve_state['buyer_count']
            holder_count = curve_state['holder_count']
            
            # Calculate buyer momentum (placeholder - would need historical data)
            buyer_momentum = 1.5  # buyers in last 5 min / buyers in previous 5 min
            
            # Calculate holder retention
            if buyer_count > 0:
                holder_retention = holder_count / buyer_count
            else:
                holder_retention = 0
            
            print(f"   👥 Buyers: {buyer_count} | Holders: {holder_count} | Retention: {holder_retention*100:.1f}%")
            
            # Build feature dictionary
            features = {
                # Basic info
                'mint': mint,
                'source': 'pumpfun',
                'symbol': 'UNKNOWN',  # Would need to fetch from metadata
                
                # Bonding curve state
                'bonding_curve_progress_pct': progress,
                'bonding_curve_sol_collected': sol_collected,
                'bonding_curve_tokens_sold': curve_state['tokens_sold'],
                'bonding_curve_graduated': curve_state['graduated'],
                
                # Price and market cap
                'price_usd': price_usd,
                'price_sol': curve_state['price_sol'],
                'market_cap_usd': market_cap,
                'market_cap_sol': sol_collected,  # SOL market cap = SOL collected
                
                # Liquidity (for bonding curve, "liquidity" = SOL in curve)
                'liq_usd': sol_collected * 200,  # Assuming SOL = $200
                'liq_sol': sol_collected,
                
                # Volume (SOL collected = total volume so far)
                'volume_total_usd': sol_collected * 200,
                'volume_total_sol': sol_collected,
                
                # Buyers and holders
                'buyer_count': buyer_count,
                'holder_count': holder_count,
                'holder_retention_pct': holder_retention * 100,
                'buyer_momentum': buyer_momentum,
                
                # Risk flags
                'near_graduation': progress > 80,
                'very_early': progress < 5,
                'low_holders': holder_count < 50,
                'low_retention': holder_retention < 0.5,
                
                # Timestamp
                'analyzed_at': datetime.now(timezone.utc),
                'age_minutes': 0  # Would need creation time
            }
            
            print(f"   ✅ Analysis complete!")
            
            return features
            
        except Exception as e:
            logger.error(f"Analysis failed for {mint}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def monitor_new_tokens(self, callback, poll_interval: int = 5):
        """
        Continuously monitor for new tokens
        
        Args:
            callback: Async function to call with new tokens
            poll_interval: Seconds between polls
        
        Example:
            async def handle_new_token(token_info):
                print(f"New token: {token_info['mint']}")
                analysis = await client.analyze_token(token_info['mint'])
                if analysis['bonding_curve_progress_pct'] < 50:
                    print("  → Good entry point!")
            
            await client.monitor_new_tokens(handle_new_token, poll_interval=5)
        """
        print("🎪 Monitoring Pump.fun for new tokens...")
        print(f"   Poll interval: {poll_interval}s")
        print("   Press Ctrl+C to stop")
        print()
        
        try:
            while True:
                # Get new tokens
                new_tokens = await self.get_new_tokens(limit=50)
                
                # Process each new token
                for token in new_tokens:
                    await callback(token)
                
                # Wait before next poll
                await asyncio.sleep(poll_interval)
                
        except KeyboardInterrupt:
            print("\n\n⏸️  Monitoring stopped")


# === HELPER FUNCTION ===
def create_pumpfun_client(helius_api_key: str) -> PumpFunClient:
    """
    Create Pump.fun client
    
    Args:
        helius_api_key: Your Helius API key
    
    Returns:
        PumpFunClient instance
    
    Example:
        client = create_pumpfun_client("YOUR_HELIUS_KEY")
        
        # Get new tokens
        new_tokens = await client.get_new_tokens()
        
        # Analyze a token
        analysis = await client.analyze_token("TOKEN_MINT")
        
        # Always close
        await client.close()
    """
    return PumpFunClient(helius_api_key)


# === EXAMPLE USAGE ===
"""
Example: Monitor Pump.fun for opportunities

import asyncio
from pumpfun.client import create_pumpfun_client

async def main():
    client = create_pumpfun_client("YOUR_HELIUS_KEY")
    
    try:
        # Get recent tokens
        new_tokens = await client.get_new_tokens(limit=10)
        
        print(f"Found {len(new_tokens)} recent tokens on Pump.fun")
        print()
        
        for token in new_tokens:
            print(f"Token: {token['mint']}")
            print(f"  Age: {token['age_minutes']:.1f} minutes")
            
            # Analyze it
            analysis = await client.analyze_token(token['mint'])
            
            if analysis:
                progress = analysis['bonding_curve_progress_pct']
                mc = analysis['market_cap_usd']
                buyers = analysis['buyer_count']
                
                print(f"  Progress: {progress:.1f}%")
                print(f"  Market Cap: ${mc:,.0f}")
                print(f"  Buyers: {buyers}")
                
                # Check if good entry
                if 10 < progress < 60 and buyers > 50:
                    print(f"  🚨 GOOD ENTRY POINT!")
                    print(f"     → {progress:.1f}% along curve")
                    print(f"     → {buyers} buyers (momentum)")
                
                print()
    
    finally:
        await client.close()

asyncio.run(main())
"""

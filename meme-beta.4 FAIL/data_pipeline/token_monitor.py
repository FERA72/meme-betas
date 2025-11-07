# data_pipeline/token_monitor.py
"""
Token Monitor - Track tokens from mint → first liquidity → first trades

This monitors newly minted tokens and waits for them to:
1. Get a liquidity pool created (Raydium/Orca/etc)
2. Start trading
3. Gather enough data for feature extraction

Think of this as a "tracker" that follows each new token through its lifecycle.
"""

import logging
import asyncio
from typing import Dict, List, Optional, Callable
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class TokenTrackingState:
    """
    Represents the current state of a token being monitored.
    
    This stores all info we collect about a token as we track it.
    """
    # Basic info
    mint: str  # Token mint address
    discovered_at: datetime  # When we first detected this mint
    
    # Metadata from mint event
    symbol: Optional[str] = None
    name: Optional[str] = None
    decimals: Optional[int] = None
    supply: Optional[int] = None
    deployer: Optional[str] = None
    
    # Liquidity pool info (filled when pool detected)
    pair_address: Optional[str] = None  # Pool address
    pool_detected_at: Optional[datetime] = None
    initial_liquidity_usd: float = 0.0
    dex_name: Optional[str] = None  # Raydium, Orca, etc
    
    # Status
    has_liquidity: bool = False  # Has a liquidity pool been created?
    has_trades: bool = False  # Have trades happened?
    monitoring_started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Check counters (to avoid checking forever)
    pool_check_count: int = 0
    max_pool_checks: int = 60  # Stop checking after 60 attempts
    
    def age_seconds(self) -> float:
        """How long we've been monitoring this token."""
        return (datetime.now(timezone.utc) - self.monitoring_started_at).total_seconds()
    
    def should_stop_monitoring(self, timeout_minutes: int = 30) -> bool:
        """
        Should we stop monitoring this token?
        
        Stop if:
        - Timeout reached (e.g. 30 minutes with no pool)
        - Max pool checks reached
        """
        age_minutes = self.age_seconds() / 60
        
        if age_minutes > timeout_minutes:
            return True
        
        if self.pool_check_count >= self.max_pool_checks:
            return True
        
        return False


class TokenMonitor:
    """
    Monitors newly minted tokens waiting for liquidity pools to appear.
    
    Flow:
    1. Add new mint to tracking
    2. Poll Dexscreener every N seconds for new pairs
    3. When pair found → extract pool data
    4. Pass to next stage (feature extraction)
    """
    
    def __init__(
        self,
        dexscreener_client,  # Your DexScreenerClient instance
        max_concurrent_tokens: int = 100,  # Max tokens to monitor at once
        pool_check_interval_seconds: int = 10,  # Check for pools every 10 seconds
        timeout_minutes: int = 30,  # Stop monitoring after 30 minutes
        on_pool_detected_callback: Optional[Callable] = None  # Called when pool found
    ):
        """
        Initialize token monitor.
        
        Args:
            dexscreener_client: Instance of DexScreenerClient for checking pools
            max_concurrent_tokens: Max number of tokens to monitor simultaneously
            pool_check_interval_seconds: How often to check for new pools
            timeout_minutes: Stop monitoring token after this many minutes
            on_pool_detected_callback: Async function to call when pool detected
                                     Should accept: (token_state: TokenTrackingState)
        """
        self.dexscreener_client = dexscreener_client
        self.max_concurrent_tokens = max_concurrent_tokens
        self.pool_check_interval_seconds = pool_check_interval_seconds
        self.timeout_minutes = timeout_minutes
        self.on_pool_detected_callback = on_pool_detected_callback
        
        # Dictionary to store tokens we're currently monitoring
        # Key = mint address, Value = TokenTrackingState
        self.tracking_tokens: Dict[str, TokenTrackingState] = {}
        
        # Stats
        self.total_tokens_tracked = 0
        self.total_pools_found = 0
        self.total_timeouts = 0
        
        # Background task handle
        self.monitoring_task: Optional[asyncio.Task] = None
        self.is_running = False
        
        logger.info(f"🔍 Token monitor initialized")
        logger.info(f"   Max concurrent: {max_concurrent_tokens}")
        logger.info(f"   Pool check interval: {pool_check_interval_seconds}s")
        logger.info(f"   Timeout: {timeout_minutes}min")
    
    async def add_token(self, mint_address: str, metadata: Dict):
        """
        Start monitoring a newly minted token.
        
        This is called by the webhook listener when a new mint is detected.
        
        Args:
            mint_address: Token mint address
            metadata: Metadata from mint event
        """
        # Check if we're already monitoring this token
        if mint_address in self.tracking_tokens:
            logger.debug(f"⏭️  Already monitoring {mint_address[:8]}...")
            return
        
        # Check if we're at max capacity
        if len(self.tracking_tokens) >= self.max_concurrent_tokens:
            logger.warning(f"⚠️  At max capacity ({self.max_concurrent_tokens}), skipping {mint_address[:8]}...")
            return
        
        # Create tracking state
        state = TokenTrackingState(
            mint=mint_address,
            discovered_at=datetime.fromisoformat(metadata.get('timestamp', datetime.now(timezone.utc).isoformat())),
            symbol=metadata.get('symbol'),
            name=metadata.get('name'),
            decimals=metadata.get('decimals'),
            supply=metadata.get('supply'),
            deployer=metadata.get('deployer')
        )
        
        # Add to tracking
        self.tracking_tokens[mint_address] = state
        self.total_tokens_tracked += 1
        
        logger.info(f"👀 Now monitoring: {mint_address[:8]}... ({state.symbol or 'UNKNOWN'})")
        logger.info(f"   Active tokens: {len(self.tracking_tokens)}")
    
    async def start_monitoring(self):
        """
        Start the background monitoring loop.
        
        This runs forever, checking for liquidity pools on all tracked tokens.
        """
        if self.is_running:
            logger.warning("⚠️  Monitor already running")
            return
        
        self.is_running = True
        logger.info("🚀 Starting token monitoring loop")
        
        # Run monitoring loop
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
    
    async def stop_monitoring(self):
        """
        Stop the monitoring loop gracefully.
        """
        logger.info("🛑 Stopping token monitor...")
        self.is_running = False
        
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        logger.info("✅ Token monitor stopped")
    
    async def _monitoring_loop(self):
        """
        Main monitoring loop - runs forever checking for pools.
        
        This loop:
        1. Iterates through all tracked tokens
        2. Checks if each token has a liquidity pool yet
        3. If pool found → call callback
        4. Remove tokens that timeout
        5. Sleep and repeat
        """
        try:
            while self.is_running:
                # Get list of tokens to check (copy to avoid modification during iteration)
                tokens_to_check = list(self.tracking_tokens.values())
                
                if not tokens_to_check:
                    # No tokens to monitor, just sleep
                    await asyncio.sleep(self.pool_check_interval_seconds)
                    continue
                
                logger.debug(f"🔄 Checking {len(tokens_to_check)} tokens for liquidity pools...")
                
                # Check each token
                for state in tokens_to_check:
                    # Skip if already has liquidity
                    if state.has_liquidity:
                        continue
                    
                    # Check if should timeout
                    if state.should_stop_monitoring(self.timeout_minutes):
                        await self._handle_timeout(state)
                        continue
                    
                    # Check for liquidity pool
                    await self._check_for_pool(state)
                
                # Sleep before next check
                await asyncio.sleep(self.pool_check_interval_seconds)
        
        except asyncio.CancelledError:
            logger.info("Monitoring loop cancelled")
        except Exception as e:
            logger.error(f"❌ Error in monitoring loop: {e}")
            self.is_running = False
    
    async def _check_for_pool(self, state: TokenTrackingState):
        """
        Check if a liquidity pool exists for this token.
        
        Uses Dexscreener API to find pairs for this token.
        
        Args:
            state: Token tracking state
        """
        state.pool_check_count += 1
        
        try:
            # Query Dexscreener for pairs with this token
            pairs = await self.dexscreener_client.get_token_pairs(state.mint)
            
            if not pairs:
                # No pairs yet
                logger.debug(f"⏳ No pools yet for {state.mint[:8]}... (check {state.pool_check_count})")
                return
            
            # Found at least one pair!
            # Take the first/largest one
            pair = pairs[0]
            
            # Extract pool data
            liquidity = pair.get('liquidity', {})
            liquidity_usd = float(liquidity.get('usd', 0))
            
            # Update state
            state.has_liquidity = True
            state.pair_address = pair.get('pairAddress', '')
            state.pool_detected_at = datetime.now(timezone.utc)
            state.initial_liquidity_usd = liquidity_usd
            state.dex_name = pair.get('dexId', 'unknown')
            
            # Calculate time from mint to pool
            time_to_pool = (state.pool_detected_at - state.discovered_at).total_seconds()
            
            logger.info(f"💧 POOL DETECTED for {state.symbol or state.mint[:8]}!")
            logger.info(f"   Pair: {state.pair_address}")
            logger.info(f"   DEX: {state.dex_name}")
            logger.info(f"   Liquidity: ${liquidity_usd:,.0f}")
            logger.info(f"   Time to pool: {time_to_pool:.0f}s")
            
            self.total_pools_found += 1
            
            # Call callback if provided
            if self.on_pool_detected_callback:
                await self.on_pool_detected_callback(state)
        
        except Exception as e:
            logger.error(f"❌ Error checking pool for {state.mint[:8]}: {e}")
    
    async def _handle_timeout(self, state: TokenTrackingState):
        """
        Handle a token that timed out (no pool found).
        
        Args:
            state: Token tracking state
        """
        logger.info(f"⏱️  Timeout: {state.mint[:8]}... (no pool after {state.age_seconds()/60:.1f}min)")
        
        # Remove from tracking
        if state.mint in self.tracking_tokens:
            del self.tracking_tokens[state.mint]
        
        self.total_timeouts += 1
    
    def get_stats(self) -> Dict:
        """
        Get monitoring statistics.
        
        Returns:
            Dictionary of stats
        """
        return {
            'total_tokens_tracked': self.total_tokens_tracked,
            'currently_tracking': len(self.tracking_tokens),
            'total_pools_found': self.total_pools_found,
            'total_timeouts': self.total_timeouts,
            'pool_detection_rate': self.total_pools_found / max(self.total_tokens_tracked, 1),
            'is_running': self.is_running
        }
    
    def log_stats(self):
        """
        Log current statistics.
        """
        stats = self.get_stats()
        
        logger.info("=" * 60)
        logger.info("📊 TOKEN MONITOR STATS")
        logger.info(f"   Tokens tracked: {stats['total_tokens_tracked']}")
        logger.info(f"   Currently tracking: {stats['currently_tracking']}")
        logger.info(f"   Pools found: {stats['total_pools_found']}")
        logger.info(f"   Timeouts: {stats['total_timeouts']}")
        logger.info(f"   Detection rate: {stats['pool_detection_rate']*100:.1f}%")
        logger.info("=" * 60)


# Example usage
async def example_pool_callback(state: TokenTrackingState):
    """
    Example callback when pool is detected.
    
    REPLACE_ME with your actual handler that:
    - Runs safety pre-gate
    - Extracts features
    - Passes to ML model
    
    Args:
        state: Token tracking state with pool info
    """
    print(f"💧 Pool detected callback!")
    print(f"   Token: {state.symbol} ({state.mint[:8]}...)")
    print(f"   Pair: {state.pair_address}")
    print(f"   Liquidity: ${state.initial_liquidity_usd:,.0f}")


async def main():
    """
    Example of how to use TokenMonitor.
    
    In your actual system, integrate this with HeliusWebhookListener.
    """
    from data_sources.dexscreener_client import DexScreenerClient
    
    # Create clients
    dex_client = DexScreenerClient()
    await dex_client.initialize()
    
    # Create monitor
    monitor = TokenMonitor(
        dexscreener_client=dex_client,
        max_concurrent_tokens=100,  # REPLACE_ME with your limit
        pool_check_interval_seconds=10,  # REPLACE_ME with your interval
        timeout_minutes=30,  # REPLACE_ME with your timeout
        on_pool_detected_callback=example_pool_callback  # REPLACE_ME with your callback
    )
    
    # Start monitoring
    await monitor.start_monitoring()
    
    # Simulate adding some tokens
    # (In real system, these come from webhook listener)
    await monitor.add_token(
        "ExampleMintAddress123",
        {
            'symbol': 'TEST',
            'name': 'Test Token',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    )
    
    # Keep running
    try:
        while True:
            await asyncio.sleep(60)
            monitor.log_stats()
    except KeyboardInterrupt:
        await monitor.stop_monitoring()
        await dex_client.close()


if __name__ == "__main__":
    asyncio.run(main())

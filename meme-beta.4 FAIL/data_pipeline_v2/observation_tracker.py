# data_pipeline_v2/observation_tracker.py
"""
OBSERVATION TRACKER - Smart "Watch & Wait" System

This tracks newly minted tokens over time and builds a TRUST SCORE.
Only enters when a token proves itself trustworthy AND still early enough.

STRATEGY:
1. Detect new mint
2. Observe for 5-30 minutes
3. Track graduation signals (Pump.fun, Raydium, etc)
4. Build trust score based on:
   - Did it graduate?
   - Is liquidity growing?
   - Are there real buyers?
   - Price stability/growth
   - Holder distribution
   - Social signals
5. Enter ONLY when trust is high enough

This is MUCH smarter than entering every new mint!
"""

import asyncio
import logging
from typing import Dict, Optional, List
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class TrustSignal:
    """A single trust indicator for a token."""
    name: str  # Signal name
    value: float  # 0-1 score
    weight: float  # How important this signal is
    timestamp: datetime  # When observed
    details: str = ""  # Extra info


@dataclass
class TokenObservation:
    """Tracks a token over time and builds trust score."""
    
    # Basic info
    mint: str
    symbol: Optional[str] = None
    name: Optional[str] = None
    discovered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Observation state
    is_observing: bool = True
    observation_started: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    observation_duration_minutes: int = 30  # REPLACE_ME: How long to observe
    
    # Graduation tracking
    has_graduated: bool = False
    graduation_time: Optional[datetime] = None
    graduation_platform: Optional[str] = None  # "pumpfun", "raydium", etc
    
    # Trust signals collected
    trust_signals: List[TrustSignal] = field(default_factory=list)
    
    # Trust score (0-100)
    current_trust_score: float = 0.0
    min_trust_to_enter: float = 70.0  # REPLACE_ME: Minimum score to enter
    
    # Price/liquidity tracking
    initial_liquidity: Optional[float] = None
    current_liquidity: Optional[float] = None
    initial_price: Optional[float] = None
    current_price: Optional[float] = None
    liquidity_growth_pct: float = 0.0
    price_change_pct: float = 0.0
    
    # Buyer tracking
    unique_buyers: int = 0
    unique_sellers: int = 0
    buy_sell_ratio: float = 0.0
    bot_activity_detected: bool = False
    
    # Decision tracking
    entry_approved: bool = False
    entry_rejected: bool = False
    rejection_reason: Optional[str] = None
    
    def calculate_trust_score(self) -> float:
        """
        Calculate overall trust score from all signals.
        
        Returns:
            Trust score 0-100
        """
        if not self.trust_signals:
            return 0.0
        
        # Weighted average of all signals
        total_weight = sum(s.weight for s in self.trust_signals)
        if total_weight == 0:
            return 0.0
        
        weighted_sum = sum(s.value * s.weight for s in self.trust_signals)
        score = (weighted_sum / total_weight) * 100
        
        self.current_trust_score = score
        return score
    
    def add_trust_signal(self, signal: TrustSignal):
        """Add a new trust signal and recalculate score."""
        self.trust_signals.append(signal)
        self.calculate_trust_score()
        
        logger.info(f"   📊 New signal: {signal.name} = {signal.value:.2f} (weight={signal.weight:.1f})")
        logger.info(f"   🎯 Trust score: {self.current_trust_score:.1f}/100")
    
    def is_ready_to_enter(self) -> bool:
        """Check if token is ready for entry."""
        return (
            self.has_graduated and
            self.current_trust_score >= self.min_trust_to_enter and
            not self.entry_rejected
        )
    
    def is_too_late(self) -> bool:
        """Check if it's too late to enter (missed the window)."""
        if not self.has_graduated:
            return False
        
        # If graduated more than 30 minutes ago, might be too late
        # REPLACE_ME: Adjust this timing
        time_since_grad = (datetime.now(timezone.utc) - self.graduation_time).total_seconds() / 60
        return time_since_grad > 30
    
    def should_stop_observing(self) -> bool:
        """Check if we should stop observing this token."""
        elapsed = (datetime.now(timezone.utc) - self.observation_started).total_seconds() / 60
        
        # Stop if:
        # 1. Observation period ended
        if elapsed >= self.observation_duration_minutes:
            return True
        
        # 2. Already entered or rejected
        if self.entry_approved or self.entry_rejected:
            return True
        
        # 3. It's too late to enter
        if self.is_too_late():
            return True
        
        return False


class ObservationTracker:
    """
    Tracks multiple tokens over time and builds trust scores.
    
    This is the SMART FILTER that prevents entering garbage tokens!
    """
    
    def __init__(
        self,
        dexscreener_client,
        birdeye_client,
        check_interval_seconds: int = 30,  # REPLACE_ME: How often to check each token
        max_concurrent_observations: int = 50  # REPLACE_ME: Max tokens to track
    ):
        """
        Initialize the observation tracker.
        
        Args:
            dexscreener_client: DexScreener API client
            birdeye_client: BirdEye API client
            check_interval_seconds: How often to check each token
            max_concurrent_observations: Max tokens to observe at once
        """
        self.dex_client = dexscreener_client
        self.birdeye_client = birdeye_client
        self.check_interval = check_interval_seconds
        self.max_concurrent = max_concurrent_observations
        
        # Active observations
        self.observations: Dict[str, TokenObservation] = {}
        
        # Stats
        self.total_observed = 0
        self.total_graduated = 0
        self.total_entered = 0
        self.total_rejected = 0
        
        logger.info("🔍 Observation Tracker initialized")
        logger.info(f"   Check interval: {check_interval_seconds}s")
        logger.info(f"   Max concurrent: {max_concurrent_observations}")
    
    async def add_token(self, mint: str, metadata: Optional[Dict] = None) -> TokenObservation:
        """
        Start observing a newly minted token.
        
        Args:
            mint: Token mint address
            metadata: Optional initial metadata
            
        Returns:
            TokenObservation object
        """
        # Check if already observing
        if mint in self.observations:
            return self.observations[mint]
        
        # Check capacity
        if len(self.observations) >= self.max_concurrent:
            logger.warning(f"⚠️  Max observations reached ({self.max_concurrent}), skipping {mint[:8]}")
            return None
        
        # Create observation
        obs = TokenObservation(
            mint=mint,
            symbol=metadata.get('symbol') if metadata else None,
            name=metadata.get('name') if metadata else None
        )
        
        self.observations[mint] = obs
        self.total_observed += 1
        
        logger.info("=" * 60)
        logger.info(f"👁️  OBSERVING NEW TOKEN: {mint[:8]}...")
        logger.info(f"   Symbol: {obs.symbol or 'Unknown'}")
        logger.info(f"   Will observe for: {obs.observation_duration_minutes} minutes")
        logger.info(f"   Active observations: {len(self.observations)}")
        logger.info("=" * 60)
        
        # Start observation loop for this token
        asyncio.create_task(self._observe_token(mint))
        
        return obs
    
    async def _observe_token(self, mint: str):
        """
        Observation loop for a single token.
        
        This runs for 5-30 minutes and collects trust signals.
        """
        obs = self.observations.get(mint)
        if not obs:
            return
        
        logger.info(f"🔍 Starting observation loop: {mint[:8]}")
        
        try:
            while obs.is_observing and not obs.should_stop_observing():
                # Check for graduation
                await self._check_graduation(obs)
                
                # Collect trust signals
                await self._collect_trust_signals(obs)
                
                # Check if ready to enter
                if obs.is_ready_to_enter():
                    logger.info("=" * 60)
                    logger.info(f"✅ TOKEN READY TO ENTER: {obs.symbol or mint[:8]}")
                    logger.info(f"   Trust score: {obs.current_trust_score:.1f}/100")
                    logger.info(f"   Graduated: {obs.graduation_platform}")
                    logger.info("=" * 60)
                    obs.entry_approved = True
                    obs.is_observing = False
                    self.total_entered += 1
                    # Callback would trigger here to start entry process
                    break
                
                # Wait before next check
                await asyncio.sleep(self.check_interval)
            
            # If we exit loop without entering
            if not obs.entry_approved:
                reason = self._determine_rejection_reason(obs)
                logger.info("=" * 60)
                logger.info(f"❌ TOKEN REJECTED: {obs.symbol or mint[:8]}")
                logger.info(f"   Reason: {reason}")
                logger.info(f"   Trust score: {obs.current_trust_score:.1f}/100")
                logger.info("=" * 60)
                obs.entry_rejected = True
                obs.rejection_reason = reason
                self.total_rejected += 1
        
        except Exception as e:
            logger.error(f"❌ Error observing {mint[:8]}: {e}")
        
        finally:
            # Clean up
            logger.info(f"🏁 Observation complete: {mint[:8]}")
            # Keep in memory for a while for stats, or remove immediately
            # del self.observations[mint]
    
    async def _check_graduation(self, obs: TokenObservation):
        """
        Check if token has graduated to a DEX.
        
        Graduation signals:
        - Listed on Pump.fun
        - Has Raydium pool
        - Has other major DEX pool
        """
        if obs.has_graduated:
            return  # Already graduated
        
        try:
            # Check for DEX pairs
            pairs = await self.dex_client.get_token_pairs(obs.mint)
            
            if pairs:
                # Found a DEX pair!
                pair = pairs[0]  # Get best pair
                
                obs.has_graduated = True
                obs.graduation_time = datetime.now(timezone.utc)
                obs.graduation_platform = pair.get('dexId', 'unknown')
                self.total_graduated += 1
                
                logger.info("=" * 60)
                logger.info(f"🎓 GRADUATION DETECTED: {obs.symbol or obs.mint[:8]}")
                logger.info(f"   Platform: {obs.graduation_platform}")
                logger.info(f"   Liquidity: ${pair.get('liquidity', {}).get('usd', 0):,.0f}")
                logger.info("=" * 60)
                
                # Store initial metrics
                obs.initial_liquidity = pair.get('liquidity', {}).get('usd', 0)
                obs.current_liquidity = obs.initial_liquidity
                obs.initial_price = float(pair.get('priceUsd', 0))
                obs.current_price = obs.initial_price
                
                # Add graduation as a strong trust signal
                obs.add_trust_signal(TrustSignal(
                    name="Graduated to DEX",
                    value=1.0,  # Max score
                    weight=3.0,  # Very important!
                    timestamp=datetime.now(timezone.utc),
                    details=f"Listed on {obs.graduation_platform}"
                ))
        
        except Exception as e:
            logger.debug(f"Error checking graduation for {obs.mint[:8]}: {e}")
    
    async def _collect_trust_signals(self, obs: TokenObservation):
        """
        Collect various trust signals for a token.
        
        Trust signals include:
        - Liquidity growth
        - Price stability/growth
        - Real buyer activity
        - Holder distribution
        - Volume trends
        """
        if not obs.has_graduated:
            return  # Can't collect most signals until graduated
        
        try:
            # Get current DEX data
            pairs = await self.dex_client.get_token_pairs(obs.mint)
            if not pairs:
                return
            
            pair = pairs[0]
            current_liq = pair.get('liquidity', {}).get('usd', 0)
            current_price = float(pair.get('priceUsd', 0))
            
            # Update current values
            obs.current_liquidity = current_liq
            obs.current_price = current_price
            
            # Calculate changes
            if obs.initial_liquidity and obs.initial_liquidity > 0:
                obs.liquidity_growth_pct = ((current_liq - obs.initial_liquidity) / obs.initial_liquidity) * 100
            
            if obs.initial_price and obs.initial_price > 0:
                obs.price_change_pct = ((current_price - obs.initial_price) / obs.initial_price) * 100
            
            # SIGNAL 1: Liquidity Growth (positive = good)
            if obs.liquidity_growth_pct > 0:
                score = min(obs.liquidity_growth_pct / 100, 1.0)  # Cap at 100% growth = 1.0
                obs.add_trust_signal(TrustSignal(
                    name="Liquidity Growing",
                    value=score,
                    weight=2.0,
                    timestamp=datetime.now(timezone.utc),
                    details=f"+{obs.liquidity_growth_pct:.1f}%"
                ))
            
            # SIGNAL 2: Price Holding/Growing (not dumping)
            if obs.price_change_pct >= -10:  # Not dumping more than 10%
                if obs.price_change_pct > 0:
                    score = min(obs.price_change_pct / 50, 1.0)  # 50% up = 1.0
                else:
                    score = 0.5  # Holding = neutral
                
                obs.add_trust_signal(TrustSignal(
                    name="Price Stable/Growing",
                    value=score,
                    weight=2.0,
                    timestamp=datetime.now(timezone.utc),
                    details=f"{obs.price_change_pct:+.1f}%"
                ))
            
            # SIGNAL 3: Volume Activity
            volume_24h = pair.get('volume', {}).get('h24', 0)
            if volume_24h > 1000:  # At least $1k volume
                score = min(volume_24h / 50000, 1.0)  # $50k = 1.0
                obs.add_trust_signal(TrustSignal(
                    name="Good Volume",
                    value=score,
                    weight=1.5,
                    timestamp=datetime.now(timezone.utc),
                    details=f"${volume_24h:,.0f}"
                ))
            
            # SIGNAL 4: Transaction Activity
            txns = pair.get('txns', {})
            buys_5m = txns.get('m5', {}).get('buys', 0)
            sells_5m = txns.get('m5', {}).get('sells', 0)
            
            if buys_5m > 0:
                obs.buy_sell_ratio = buys_5m / max(sells_5m, 1)
                
                # More buys than sells = good
                if obs.buy_sell_ratio > 1.0:
                    score = min(obs.buy_sell_ratio / 3.0, 1.0)  # 3:1 ratio = 1.0
                    obs.add_trust_signal(TrustSignal(
                        name="Buy Pressure",
                        value=score,
                        weight=1.5,
                        timestamp=datetime.now(timezone.utc),
                        details=f"{obs.buy_sell_ratio:.1f}:1 ratio"
                    ))
            
            # SIGNAL 5: Not a bot farm (check for organic activity)
            # If too many transactions in short time = likely bots
            total_txns_5m = buys_5m + sells_5m
            if total_txns_5m < 50:  # Not excessive
                obs.add_trust_signal(TrustSignal(
                    name="Organic Activity",
                    value=0.8,
                    weight=1.0,
                    timestamp=datetime.now(timezone.utc),
                    details="Not bot farm"
                ))
        
        except Exception as e:
            logger.debug(f"Error collecting signals for {obs.mint[:8]}: {e}")
    
    def _determine_rejection_reason(self, obs: TokenObservation) -> str:
        """Determine why a token was rejected."""
        if not obs.has_graduated:
            return "Never graduated to DEX"
        
        if obs.is_too_late():
            return "Missed entry window"
        
        if obs.current_trust_score < obs.min_trust_to_enter:
            return f"Trust score too low ({obs.current_trust_score:.1f} < {obs.min_trust_to_enter:.1f})"
        
        if obs.price_change_pct < -20:
            return f"Price dumped ({obs.price_change_pct:.1f}%)"
        
        if obs.liquidity_growth_pct < -30:
            return f"Liquidity drained ({obs.liquidity_growth_pct:.1f}%)"
        
        return "Observation timeout"
    
    def get_stats(self) -> Dict:
        """Get observation statistics."""
        return {
            'total_observed': self.total_observed,
            'currently_observing': len(self.observations),
            'total_graduated': self.total_graduated,
            'total_entered': self.total_entered,
            'total_rejected': self.total_rejected,
            'success_rate': f"{(self.total_entered / max(self.total_observed, 1)) * 100:.1f}%"
        }
    
    def log_stats(self):
        """Log statistics."""
        stats = self.get_stats()
        
        logger.info("=" * 60)
        logger.info("📊 OBSERVATION TRACKER STATISTICS")
        logger.info(f"   Total observed: {stats['total_observed']}")
        logger.info(f"   Currently observing: {stats['currently_observing']}")
        logger.info(f"   Graduated: {stats['total_graduated']}")
        logger.info(f"   Entered: {stats['total_entered']}")
        logger.info(f"   Rejected: {stats['total_rejected']}")
        logger.info(f"   Success rate: {stats['success_rate']}")
        logger.info("=" * 60)

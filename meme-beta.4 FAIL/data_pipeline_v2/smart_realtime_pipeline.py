# data_pipeline_v2/smart_realtime_pipeline.py
"""
SMART REAL-TIME PIPELINE - "Watch & Wait" Strategy

This is the UPGRADED version that:
1. Detects new mints
2. OBSERVES them for 5-30 minutes
3. Waits for GRADUATION signals
4. Builds TRUST SCORE over time
5. Only ENTERS when trust is HIGH and timing is RIGHT

This is MUCH smarter than entering every new mint!
Only 1-5% of new mints are worth entering - this finds them!
"""

import logging
import asyncio
from typing import Dict, Optional
from datetime import datetime, timezone

# Import data sources
from data_sources.dexscreener_client import DexScreenerClient
from data_sources.birdeye_client import BirdEyeClient

# Import V2 components
from data_pipeline_v2.observation_tracker import ObservationTracker, TokenObservation

# Import V1 components we still use
from data_pipeline.helius_webhook_listener import HeliusWebhookListener
from data_pipeline.safety_pregate import SafetyPreGate
from data_pipeline.feature_extractor import FeatureExtractor

# Import existing ML
from ml_agent.agent import MLAgent

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SmartRealtimePipeline:
    """
    Smart pipeline with "Watch & Wait" strategy.
    
    FLOW:
    1. Mint detected → Start observing
    2. Watch for 5-30 minutes
    3. Track graduation + trust signals
    4. Only enter when trust is high
    5. Simulate trade with live data
    6. Learn from outcome
    """
    
    def __init__(
        self,
        birdeye_api_key: str = "REPLACE_ME",  # Your BirdEye API key
        webhook_port: int = 8080,  # REPLACE_ME if needed
        min_liq_usd: float = 3000.0,  # REPLACE_ME
        max_top_holder_pct: float = 0.60,  # REPLACE_ME
        observation_minutes: int = 30,  # REPLACE_ME: How long to observe
        min_trust_score: float = 70.0,  # REPLACE_ME: Min trust to enter
        ml_model_path: Optional[str] = None  # REPLACE_ME: Path to trained model
    ):
        """Initialize the smart pipeline."""
        logger.info("=" * 70)
        logger.info("🧠 SMART REAL-TIME PIPELINE - Watch & Wait Strategy")
        logger.info("=" * 70)
        logger.info("")
        logger.info("This pipeline:")
        logger.info("  1. Detects new mints")
        logger.info("  2. OBSERVES for graduation signals")
        logger.info("  3. Builds TRUST SCORE over time")
        logger.info("  4. Only enters when TRUSTWORTHY + EARLY")
        logger.info("  5. Much better than entering every mint!")
        logger.info("")
        logger.info("=" * 70)
        
        # Initialize API clients
        self.dex_client = DexScreenerClient()
        self.birdeye_client = BirdEyeClient(api_key=birdeye_api_key)
        
        # Initialize components
        self.observation_tracker = ObservationTracker(
            dexscreener_client=self.dex_client,
            birdeye_client=self.birdeye_client,
            check_interval_seconds=30,
            max_concurrent_observations=50
        )
        
        self.feature_extractor = FeatureExtractor()
        
        self.safety_gate = SafetyPreGate(
            min_liq_usd=min_liq_usd,
            max_top_holder_pct=max_top_holder_pct,
            require_mint_revoked=True,
            require_freeze_disabled=True,
            min_decimals=6,
            max_decimals=9
        )
        
        self.webhook_listener = HeliusWebhookListener(
            port=webhook_port,
            webhook_path="/webhook/mint",
            on_mint_callback=self._on_mint_detected
        )
        
        # Initialize ML Agent
        self.ml_agent = MLAgent(state_dim=100, hidden_dim=256)
        
        if ml_model_path:
            try:
                self.ml_agent.load(ml_model_path)
                logger.info(f"✅ Loaded ML model from {ml_model_path}")
            except Exception as e:
                logger.warning(f"⚠️  Could not load ML model: {e}")
        
        # Config
        self.min_trust_score = min_trust_score
        self.observation_minutes = observation_minutes
        
        # Active simulations
        self.active_simulations: Dict[str, Dict] = {}
        
        # Stats
        self.total_mints_detected = 0
        self.total_entered = 0
        self.total_rejected = 0
        
        logger.info("✅ Smart Pipeline initialized!")
    
    async def start(self):
        """Start the smart pipeline."""
        logger.info("=" * 70)
        logger.info("🚀 STARTING SMART PIPELINE")
        logger.info("=" * 70)
        logger.info(f"📋 Configuration:")
        logger.info(f"   Observation period: {self.observation_minutes} minutes")
        logger.info(f"   Min trust score: {self.min_trust_score}/100")
        logger.info(f"   Min liquidity: ${self.safety_gate.min_liq_usd:,.0f}")
        logger.info("=" * 70)
        
        logger.info("✅ All components started")
        logger.info("📡 Waiting for Helius webhooks...")
        logger.info("💡 Configure webhooks in Helius dashboard")
        
        # Start webhook listener
        await self.webhook_listener.start()
    
    async def _on_mint_detected(self, mint_address: str, metadata: Dict):
        """
        Called when new mint detected.
        
        STEP 1: Start observing the token.
        """
        self.total_mints_detected += 1
        
        logger.info("=" * 70)
        logger.info(f"🪙 NEW MINT DETECTED: {mint_address[:8]}...")
        logger.info(f"   Symbol: {metadata.get('symbol', 'UNKNOWN')}")
        logger.info(f"   Total detected: {self.total_mints_detected}")
        logger.info("=" * 70)
        
        # Start observing this token
        obs = await self.observation_tracker.add_token(mint_address, metadata)
        
        if obs:
            # Set up callback for when token is ready
            asyncio.create_task(self._wait_for_ready(mint_address))
    
    async def _wait_for_ready(self, mint: str):
        """
        Wait for token to be ready for entry.
        
        This monitors the observation and triggers entry when approved.
        """
        while True:
            obs = self.observation_tracker.observations.get(mint)
            
            if not obs:
                break  # Token removed from observations
            
            # Check if approved for entry
            if obs.entry_approved:
                logger.info(f"✅ Token approved for entry: {mint[:8]}")
                await self._process_approved_token(obs)
                break
            
            # Check if rejected
            if obs.entry_rejected:
                self.total_rejected += 1
                break
            
            # Check if observation stopped
            if not obs.is_observing:
                break
            
            # Wait before checking again
            await asyncio.sleep(10)
    
    async def _process_approved_token(self, obs: TokenObservation):
        """
        Process a token that passed observation.
        
        STEP 2: Run safety checks and prepare for entry.
        """
        logger.info("=" * 70)
        logger.info(f"🔍 PROCESSING APPROVED TOKEN: {obs.symbol or obs.mint[:8]}")
        logger.info(f"   Trust score: {obs.current_trust_score:.1f}/100")
        logger.info("=" * 70)
        
        # Get full pool data
        pairs = await self.dex_client.get_token_pairs(obs.mint)
        if not pairs:
            logger.warning("❌ Could not fetch pool data")
            return
        
        pool_data = pairs[0]
        
        # Run safety pre-gate
        token_data = {
            'mint': obs.mint,
            'symbol': obs.symbol,
            'name': obs.name,
            'decimals': pool_data.get('baseToken', {}).get('decimals', 9),
            'liquidity_usd': obs.current_liquidity
        }
        
        logger.info("🚦 Running safety pre-gate...")
        safety_result = await self.safety_gate.check_token(
            token_data=token_data,
            pool_data=pool_data,
            holder_data=None
        )
        
        if not safety_result.passed:
            logger.warning(f"❌ Safety REJECTED: {safety_result.rejection_reason}")
            return
        
        logger.info("✅ Safety PASSED")
        
        # Extract features
        await self._extract_and_enter(obs, token_data, pool_data)
    
    async def _extract_and_enter(self, obs: TokenObservation, token_data: Dict, pool_data: Dict):
        """
        Extract features and make ML decision.
        
        STEP 3: Get ML approval and start simulation.
        """
        logger.info("🔧 Extracting features...")
        
        # Get Birdeye data
        birdeye_data = await self._get_birdeye_data(obs.mint)
        
        # Extract features
        features = await self.feature_extractor.extract_features(
            token_state=token_data,
            pool_data=pool_data,
            birdeye_data=birdeye_data
        )
        
        ml_format = self.feature_extractor.format_for_ml_agent(features)
        
        logger.info(f"✅ Extracted {len(features)} features")
        
        # Get ML decision
        logger.info("🤖 Getting ML decision...")
        should_enter, confidence, details = self.ml_agent.decide_entry(ml_format)
        
        logger.info(f"   Should enter: {should_enter}")
        logger.info(f"   Confidence: {confidence:.2f}")
        
        if should_enter:
            self.total_entered += 1
            logger.info("✅ ML APPROVED - Starting simulation")
            await self._start_simulation(ml_format, features, obs, confidence, details)
        else:
            logger.info("❌ ML REJECTED")
    
    async def _start_simulation(
        self,
        ml_format: Dict,
        features: Dict,
        obs: TokenObservation,
        confidence: float,
        details: Dict
    ):
        """
        Start simulated trade.
        
        STEP 4: Execute simulation with live data.
        """
        logger.info("=" * 70)
        logger.info(f"📊 STARTING SIMULATION")
        logger.info(f"   Token: {obs.symbol or obs.mint[:8]}")
        logger.info(f"   Entry price: ${ml_format['price_usd']:.8f}")
        logger.info(f"   Liquidity: ${ml_format['liquidity_usd']:,.0f}")
        logger.info(f"   Trust score: {obs.current_trust_score:.1f}/100")
        logger.info(f"   ML confidence: {confidence:.2f}")
        logger.info("=" * 70)
        
        simulation = {
            'mint': obs.mint,
            'symbol': obs.symbol,
            'start_time': datetime.now(timezone.utc),
            'entry_price': ml_format['price_usd'],
            'entry_liquidity': ml_format['liquidity_usd'],
            'trust_score': obs.current_trust_score,
            'ml_confidence': confidence,
            'position_size_usd': 50.0,  # REPLACE_ME
            'ml_format': ml_format,
            'features': features,
            'state': 'active',
            'peak_price': ml_format['price_usd'],
            'current_pnl_pct': 0.0
        }
        
        self.active_simulations[obs.mint] = simulation
        
        # Start monitoring
        asyncio.create_task(self._monitor_simulation(obs.mint))
    
    async def _monitor_simulation(self, mint: str):
        """Monitor simulation and handle exit."""
        simulation = self.active_simulations.get(mint)
        if not simulation:
            return
        
        logger.info(f"👀 Monitoring simulation: {mint[:8]}...")
        
        max_duration = 60 * 60  # 60 minutes
        start_time = simulation['start_time']
        check_interval = 15  # 15 seconds
        
        try:
            while True:
                if mint not in self.active_simulations:
                    break
                
                elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
                if elapsed > max_duration:
                    await self._exit_simulation(mint, 'timeout')
                    break
                
                # Get current price
                current_price = await self._get_current_price(mint)
                
                if current_price:
                    entry_price = simulation['entry_price']
                    pnl_pct = ((current_price - entry_price) / entry_price) * 100
                    
                    simulation['current_price'] = current_price
                    simulation['current_pnl_pct'] = pnl_pct
                    simulation['peak_price'] = max(simulation['peak_price'], current_price)
                    
                    # Update ML format
                    ml_format = simulation['ml_format'].copy()
                    ml_format['price_usd'] = current_price
                    
                    position = {
                        'entry_price': entry_price,
                        'entry_time': start_time,
                        'current_price': current_price,
                        'peak_price': simulation['peak_price']
                    }
                    
                    # Check exit
                    should_exit, reason, exit_details = self.ml_agent.decide_exit(ml_format, position)
                    
                    if should_exit:
                        logger.info(f"🚪 Exit signal: {mint[:8]} - {reason}")
                        await self._exit_simulation(mint, reason)
                        break
                    
                    # Log progress
                    if int(elapsed) % 60 == 0:
                        logger.info(f"📈 {mint[:8]}: PnL {pnl_pct:+.1f}% | {elapsed/60:.0f}m")
                
                await asyncio.sleep(check_interval)
        
        except Exception as e:
            logger.error(f"❌ Error: {e}")
            await self._exit_simulation(mint, 'error')
    
    async def _exit_simulation(self, mint: str, reason: str):
        """Exit simulation and record outcome."""
        simulation = self.active_simulations.get(mint)
        if not simulation:
            return
        
        entry_price = simulation['entry_price']
        current_price = simulation.get('current_price', entry_price)
        pnl_pct = ((current_price - entry_price) / entry_price) * 100
        final_multiplier = current_price / entry_price
        
        duration = (datetime.now(timezone.utc) - simulation['start_time']).total_seconds()
        
        logger.info("=" * 70)
        logger.info(f"🏁 SIMULATION COMPLETE: {simulation['symbol'] or mint[:8]}")
        logger.info(f"   Exit reason: {reason}")
        logger.info(f"   PnL: {pnl_pct:+.2f}%")
        logger.info(f"   Multiplier: {final_multiplier:.2f}×")
        logger.info(f"   Duration: {duration/60:.1f} min")
        logger.info(f"   Trust score: {simulation['trust_score']:.1f}/100")
        logger.info("=" * 70)
        
        # Create outcome for learning
        trade_outcome = {
            'entry_state': simulation['ml_format'],
            'features': simulation['features'],
            'entry_price': entry_price,
            'exit_price': current_price,
            'exit_reason': reason,
            'pnl_pct': pnl_pct,
            'final_multiplier': final_multiplier,
            'duration_seconds': duration,
            'peak_price': simulation['peak_price'],
            'entry_confidence': simulation['ml_confidence'],
            'trust_score': simulation['trust_score']
        }
        
        # STEP 5: Learn from outcome
        self.ml_agent.learn_from_trade(trade_outcome)
        
        del self.active_simulations[mint]
        
        # Save model periodically
        if self.ml_agent.trades_learned % 10 == 0:
            model_path = f"models/smart_ml_agent_trades_{self.ml_agent.trades_learned}.npz"
            self.ml_agent.save(model_path)
            logger.info(f"💾 Model saved: {model_path}")
    
    async def _get_birdeye_data(self, mint: str) -> Optional[Dict]:
        """Get Birdeye enrichment data."""
        try:
            return await self.birdeye_client.get_token_trade_data(mint)
        except:
            return None
    
    async def _get_current_price(self, mint: str) -> Optional[float]:
        """Get current token price."""
        try:
            pairs = await self.dex_client.get_token_pairs(mint)
            if pairs:
                return float(pairs[0].get('priceUsd', 0))
        except:
            pass
        return None
    
    def get_stats(self) -> Dict:
        """Get pipeline statistics."""
        obs_stats = self.observation_tracker.get_stats()
        
        return {
            **obs_stats,
            'total_simulations': self.total_entered,
            'active_simulations': len(self.active_simulations),
            'ml_trades_learned': self.ml_agent.trades_learned
        }
    
    def log_stats(self):
        """Log all statistics."""
        stats = self.get_stats()
        
        logger.info("=" * 70)
        logger.info("📊 SMART PIPELINE STATISTICS")
        logger.info(f"   Mints detected: {stats['total_observed']}")
        logger.info(f"   Currently observing: {stats['currently_observing']}")
        logger.info(f"   Graduated: {stats['total_graduated']}")
        logger.info(f"   Entered: {stats['total_entered']}")
        logger.info(f"   Rejected: {stats['total_rejected']}")
        logger.info(f"   Success rate: {stats['success_rate']}")
        logger.info(f"   Active sims: {stats['active_simulations']}")
        logger.info(f"   ML learned: {stats['ml_trades_learned']}")
        logger.info("=" * 70)

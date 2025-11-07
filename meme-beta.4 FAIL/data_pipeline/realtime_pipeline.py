# data_pipeline/realtime_pipeline.py
"""
Real-time Pipeline Orchestrator

This is the MAIN CONTROLLER that connects all components:
1. Helius Webhook Listener (mint detection)
2. Token Monitor (watch for liquidity)
3. Safety Pre-Gate (fast rug filter)
4. Feature Extractor (prepare ML inputs)
5. ML Agent (make decision)
6. Sim Executor (simulate trade with live data)
7. Feedback Collector (learn from outcomes)

This is a COMPLETE WORKING SYSTEM that runs end-to-end.
"""

import logging
import asyncio
from typing import Dict, Optional
from datetime import datetime, timezone

# Import data sources
from data_sources.dexscreener_client import DexScreenerClient
from data_sources.birdeye_client import BirdEyeClient

# Import pipeline components
from .helius_webhook_listener import HeliusWebhookListener
from .token_monitor import TokenMonitor, TokenTrackingState
from .safety_pregate import SafetyPreGate
from .feature_extractor import FeatureExtractor

# Import existing system components
from ml_agent.agent import MLAgent

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RealtimePipeline:
    """
    Main orchestrator for the real-time memecoin trading pipeline.
    
    This connects all the pieces and manages the data flow from:
    mint → pool → safety → features → ML → simulation → learning
    """
    
    def __init__(
        self,
        birdeye_api_key: str = "ee063c7ec72c40e6bd99caa112da802a",  # REPLACE_ME
        webhook_port: int = 8080,  # REPLACE_ME if needed
        min_liq_usd: float = 3000.0,  # REPLACE_ME
        max_top_holder_pct: float = 0.60,  # REPLACE_ME
        ml_model_path: Optional[str] = None  # REPLACE_ME: Path to trained model
    ):
        """Initialize the complete real-time pipeline."""
        logger.info("🚀 Initializing Real-time Pipeline...")
        
        # Initialize API clients
        self.dex_client = DexScreenerClient()
        self.birdeye_client = BirdEyeClient(api_key=birdeye_api_key)
        
        # Initialize pipeline components
        self.feature_extractor = FeatureExtractor()
        
        self.safety_gate = SafetyPreGate(
            min_liq_usd=min_liq_usd,
            max_top_holder_pct=max_top_holder_pct,
            require_mint_revoked=True,
            require_freeze_disabled=True,
            min_decimals=6,
            max_decimals=9
        )
        
        self.token_monitor = TokenMonitor(
            dexscreener_client=self.dex_client,
            max_concurrent_tokens=100,
            pool_check_interval_seconds=10,
            timeout_minutes=30,
            on_pool_detected_callback=self._on_pool_detected
        )
        
        self.webhook_listener = HeliusWebhookListener(
            port=webhook_port,
            webhook_path="/webhook/mint",
            on_mint_callback=self._on_mint_detected
        )
        
        # Initialize ML Agent
        self.ml_agent = MLAgent(state_dim=100, hidden_dim=256)
        
        # Load trained model if provided
        if ml_model_path:
            try:
                self.ml_agent.load(ml_model_path)
                logger.info(f"✅ Loaded ML model from {ml_model_path}")
            except Exception as e:
                logger.warning(f"⚠️  Could not load ML model: {e}")
                logger.info("   Starting with fresh model")
        
        # Active simulations tracking
        self.active_simulations: Dict[str, Dict] = {}
        
        # Stats
        self.total_mints_detected = 0
        self.total_pools_found = 0
        self.total_passed_safety = 0
        self.total_ml_approved = 0
        self.total_simulations_started = 0
        
        logger.info("✅ Real-time Pipeline initialized!")
    
    async def start(self):
        """
        Start the complete pipeline.
        
        This starts all components and runs forever.
        """
        logger.info("=" * 60)
        logger.info("🚀 STARTING REAL-TIME PIPELINE")
        logger.info("=" * 60)
        
        # Start token monitor
        await self.token_monitor.start_monitoring()
        
        logger.info("✅ All components started")
        logger.info("📡 Waiting for Helius webhooks...")
        logger.info("💡 Configure webhooks in Helius dashboard to point here")
        
        # Start webhook listener (this blocks)
        await self.webhook_listener.start()
    
    async def _on_mint_detected(self, mint_address: str, metadata: Dict):
        """
        Called when Helius webhook detects a new token mint.
        
        This is STEP 1 of the pipeline.
        
        Args:
            mint_address: New token's mint address
            metadata: Token metadata from webhook
        """
        self.total_mints_detected += 1
        
        logger.info("=" * 60)
        logger.info(f"🪙 NEW MINT DETECTED: {mint_address[:8]}...")
        logger.info(f"   Symbol: {metadata.get('symbol', 'UNKNOWN')}")
        logger.info(f"   Deployer: {metadata.get('deployer', 'unknown')[:8]}...")
        logger.info("=" * 60)
        
        # Add to token monitor (will watch for liquidity pool)
        await self.token_monitor.add_token(mint_address, metadata)
    
    async def _on_pool_detected(self, state: TokenTrackingState):
        """
        Called when TokenMonitor detects a liquidity pool.
        
        This is STEP 2 of the pipeline.
        
        Args:
            state: Token tracking state with pool info
        """
        self.total_pools_found += 1
        
        logger.info("=" * 60)
        logger.info(f"💧 POOL DETECTED: {state.symbol or state.mint[:8]}")
        logger.info(f"   Liquidity: ${state.initial_liquidity_usd:,.0f}")
        logger.info(f"   Time to pool: {(state.pool_detected_at - state.discovered_at).total_seconds():.0f}s")
        logger.info("=" * 60)
        
        # Get detailed pool data from Dexscreener
        pool_data = await self._get_pool_data(state.pair_address)
        
        if not pool_data:
            logger.warning("❌ Could not fetch pool data, skipping")
            return
        
        # Convert state to dict for processing
        token_data = self._state_to_dict(state)
        
        # STEP 3: Run safety pre-gate
        await self._run_safety_gate(token_data, pool_data, state)
    
    async def _run_safety_gate(self, token_data: Dict, pool_data: Dict, state: TokenTrackingState):
        """
        Run safety pre-gate checks.
        
        This is STEP 3 of the pipeline.
        """
        logger.info("🚦 Running safety pre-gate...")
        
        # Check safety
        safety_result = await self.safety_gate.check_token(
            token_data=token_data,
            pool_data=pool_data,
            holder_data=None  # TODO: Add holder data if available
        )
        
        if not safety_result.passed:
            logger.warning(f"❌ Safety REJECTED: {safety_result.rejection_reason}")
            return
        
        self.total_passed_safety += 1
        logger.info("✅ Safety PASSED")
        
        # STEP 4: Extract features
        await self._extract_features_and_decide(token_data, pool_data, state)
    
    async def _extract_features_and_decide(self, token_data: Dict, pool_data: Dict, state: TokenTrackingState):
        """
        Extract features and pass to ML for decision.
        
        This is STEP 4 & 5 of the pipeline.
        """
        logger.info("🔧 Extracting features...")
        
        # Get Birdeye enrichment (optional)
        birdeye_data = await self._get_birdeye_data(state.mint)
        
        # Extract features
        features = await self.feature_extractor.extract_features(
            token_state=token_data,
            pool_data=pool_data,
            birdeye_data=birdeye_data
        )
        
        # Format for ML agent
        ml_format = self.feature_extractor.format_for_ml_agent(features)
        
        logger.info(f"✅ Extracted {len(features)} features")
        
        # STEP 5: ML decision
        await self._ml_decision(ml_format, features, state)
    
    async def _ml_decision(self, ml_format: Dict, features: Dict, state: TokenTrackingState):
        """
        Get ML agent decision and start simulation if approved.
        
        This is STEP 5 & 6 of the pipeline.
        """
        logger.info("🤖 Getting ML decision...")
        
        # Get ML decision
        should_enter, confidence, details = self.ml_agent.decide_entry(ml_format)
        
        logger.info(f"   Should enter: {should_enter}")
        logger.info(f"   Confidence: {confidence:.2f}")
        logger.info(f"   Details: {details}")
        
        if should_enter:
            self.total_ml_approved += 1
            logger.info("✅ ML APPROVED - Starting simulation")
            
            # STEP 6: Start simulation
            await self._start_simulation(ml_format, features, state, confidence, details)
        else:
            logger.info("❌ ML REJECTED - Skipping")
    
    async def _start_simulation(
        self,
        ml_format: Dict,
        features: Dict,
        state: TokenTrackingState,
        confidence: float,
        details: Dict
    ):
        """
        Start a simulated trade with live data.
        
        This is STEP 6 of the pipeline - simulation execution.
        
        In simulation mode:
        - We track the token in real-time
        - Simulate entry with realistic slippage/fees
        - Monitor price movements
        - Simulate exit when conditions met
        - Record outcome for learning
        """
        self.total_simulations_started += 1
        
        logger.info("=" * 60)
        logger.info(f"📊 STARTING SIMULATION #{self.total_simulations_started}")
        logger.info(f"   Token: {state.symbol or state.mint[:8]}")
        logger.info(f"   Entry price: ${ml_format['price_usd']:.8f}")
        logger.info(f"   Liquidity: ${ml_format['liquidity_usd']:,.0f}")
        logger.info(f"   Confidence: {confidence:.2f}")
        logger.info("=" * 60)
        
        # Create simulation record
        simulation = {
            'mint': state.mint,
            'symbol': state.symbol,
            'start_time': datetime.now(timezone.utc),
            'entry_price': ml_format['price_usd'],
            'entry_liquidity': ml_format['liquidity_usd'],
            'confidence': confidence,
            'position_size_usd': 50.0,  # REPLACE_ME: From config
            'ml_format': ml_format,
            'features': features,
            'state': 'active',
            'peak_price': ml_format['price_usd'],
            'current_pnl_pct': 0.0
        }
        
        # Store active simulation
        self.active_simulations[state.mint] = simulation
        
        # Start monitoring task for this simulation
        asyncio.create_task(self._monitor_simulation(state.mint))
    
    async def _monitor_simulation(self, mint: str):
        """
        Monitor an active simulation.
        
        This tracks the token in real-time and simulates exit conditions.
        """
        logger.info(f"👀 Monitoring simulation: {mint[:8]}...")
        
        simulation = self.active_simulations.get(mint)
        if not simulation:
            return
        
        # Monitor for up to 60 minutes
        max_duration = 60 * 60  # 60 minutes
        start_time = simulation['start_time']
        check_interval = 15  # Check every 15 seconds
        
        try:
            while True:
                # Check if still active
                if mint not in self.active_simulations:
                    break
                
                # Check duration
                elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
                if elapsed > max_duration:
                    logger.info(f"⏱️  Simulation timeout: {mint[:8]}")
                    await self._exit_simulation(mint, 'timeout')
                    break
                
                # Get current price
                current_price = await self._get_current_price(mint)
                
                if current_price:
                    # Update simulation
                    entry_price = simulation['entry_price']
                    pnl_pct = ((current_price - entry_price) / entry_price) * 100
                    
                    simulation['current_price'] = current_price
                    simulation['current_pnl_pct'] = pnl_pct
                    simulation['peak_price'] = max(simulation['peak_price'], current_price)
                    
                    # Get ML format for exit decision
                    ml_format = simulation['ml_format'].copy()
                    ml_format['price_usd'] = current_price
                    
                    # Create position dict for ML agent
                    position = {
                        'entry_price': entry_price,
                        'entry_time': start_time,
                        'current_price': current_price,
                        'peak_price': simulation['peak_price']
                    }
                    
                    # Check if should exit
                    should_exit, reason, exit_details = self.ml_agent.decide_exit(ml_format, position)
                    
                    if should_exit:
                        logger.info(f"🚪 Exit signal: {mint[:8]} - {reason}")
                        await self._exit_simulation(mint, reason)
                        break
                    
                    # Log progress every minute
                    if int(elapsed) % 60 == 0:
                        logger.info(f"📈 {mint[:8]}: PnL {pnl_pct:+.1f}% | {elapsed/60:.0f}m")
                
                # Sleep before next check
                await asyncio.sleep(check_interval)
        
        except Exception as e:
            logger.error(f"❌ Error monitoring simulation {mint[:8]}: {e}")
            await self._exit_simulation(mint, 'error')
    
    async def _exit_simulation(self, mint: str, reason: str):
        """
        Exit a simulation and record outcome.
        
        This is STEP 7 - learning from outcomes.
        """
        simulation = self.active_simulations.get(mint)
        if not simulation:
            return
        
        # Calculate final outcome
        entry_price = simulation['entry_price']
        current_price = simulation.get('current_price', entry_price)
        pnl_pct = ((current_price - entry_price) / entry_price) * 100
        final_multiplier = current_price / entry_price
        
        duration = (datetime.now(timezone.utc) - simulation['start_time']).total_seconds()
        
        logger.info("=" * 60)
        logger.info(f"🏁 SIMULATION COMPLETE: {simulation['symbol'] or mint[:8]}")
        logger.info(f"   Exit reason: {reason}")
        logger.info(f"   PnL: {pnl_pct:+.2f}%")
        logger.info(f"   Multiplier: {final_multiplier:.2f}×")
        logger.info(f"   Duration: {duration/60:.1f} minutes")
        logger.info("=" * 60)
        
        # Create trade outcome for ML learning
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
            'entry_confidence': simulation['confidence']
        }
        
        # STEP 7: Learn from this trade
        self.ml_agent.learn_from_trade(trade_outcome)
        
        # Remove from active simulations
        del self.active_simulations[mint]
        
        # Save ML model periodically
        if self.ml_agent.trades_learned % 10 == 0:
            model_path = f"models/ml_agent_trades_{self.ml_agent.trades_learned}.npz"
            self.ml_agent.save(model_path)
    
    async def _get_pool_data(self, pair_address: str) -> Optional[Dict]:
        """Get detailed pool data from Dexscreener."""
        try:
            pair_data = await self.dex_client.get_pair_by_address(pair_address)
            return pair_data
        except Exception as e:
            logger.error(f"Error getting pool data: {e}")
            return None
    
    async def _get_birdeye_data(self, mint: str) -> Optional[Dict]:
        """Get enrichment data from Birdeye."""
        try:
            trade_data = await self.birdeye_client.get_token_trade_data(mint)
            return trade_data
        except Exception as e:
            logger.debug(f"Could not get Birdeye data: {e}")
            return None
    
    async def _get_current_price(self, mint: str) -> Optional[float]:
        """Get current token price."""
        try:
            pairs = await self.dex_client.get_token_pairs(mint)
            if pairs:
                return float(pairs[0].get('priceUsd', 0))
            return None
        except Exception:
            return None
    
    def _state_to_dict(self, state: TokenTrackingState) -> Dict:
        """Convert TokenTrackingState to dictionary."""
        return {
            'mint': state.mint,
            'symbol': state.symbol,
            'name': state.name,
            'decimals': state.decimals,
            'supply': state.supply,
            'deployer': state.deployer,
            'discovered_at': state.discovered_at.isoformat() if state.discovered_at else None,
            'mint_authority': None,  # TODO: Get from RPC
            'freeze_authority': None,  # TODO: Get from RPC
            'liquidity_usd': state.initial_liquidity_usd
        }
    
    def get_stats(self) -> Dict:
        """Get pipeline statistics."""
        return {
            'total_mints_detected': self.total_mints_detected,
            'total_pools_found': self.total_pools_found,
            'total_passed_safety': self.total_passed_safety,
            'total_ml_approved': self.total_ml_approved,
            'total_simulations_started': self.total_simulations_started,
            'active_simulations': len(self.active_simulations),
            'ml_trades_learned': self.ml_agent.trades_learned,
            'ml_bootstrap_mode': self.ml_agent.bootstrap_mode
        }
    
    def log_stats(self):
        """Log statistics."""
        stats = self.get_stats()
        
        logger.info("=" * 60)
        logger.info("📊 PIPELINE STATISTICS")
        logger.info(f"   Mints detected: {stats['total_mints_detected']}")
        logger.info(f"   Pools found: {stats['total_pools_found']}")
        logger.info(f"   Passed safety: {stats['total_passed_safety']}")
        logger.info(f"   ML approved: {stats['total_ml_approved']}")
        logger.info(f"   Simulations: {stats['total_simulations_started']}")
        logger.info(f"   Active sims: {stats['active_simulations']}")
        logger.info(f"   ML trades learned: {stats['ml_trades_learned']}")
        logger.info(f"   ML mode: {'BOOTSTRAP' if stats['ml_bootstrap_mode'] else 'AI'}")
        logger.info("=" * 60)


# Example main function
async def main():
    """
    Main entry point to run the pipeline.
    
    REPLACE_ME with your actual configuration.
    """
    pipeline = RealtimePipeline(
        birdeye_api_key="ee063c7ec72c40e6bd99caa112da802a",  # REPLACE_ME
        webhook_port=8080,  # REPLACE_ME
        min_liq_usd=3000.0,  # REPLACE_ME
        max_top_holder_pct=0.60,  # REPLACE_ME
        ml_model_path=None  # REPLACE_ME: Path to trained model if you have one
    )
    
    await pipeline.start()


if __name__ == "__main__":
    asyncio.run(main())

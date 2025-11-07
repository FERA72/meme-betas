# runner.py
# Advanced async bot with regime-aware scoring
import asyncio
import time
from datetime import datetime, timezone
from typing import Set, Dict

from core import config as CFG
from core.helius import HeliusClient, extract_mints_from_tx
from core.market import MarketClient
from core.scoring import score_token, determine_regime
from core.safety import run_all_safety_checks, calculate_risk_score
from core.notifier import post_signal
from core import store

class AdvancedMemeBot:
    """
    Advanced memecoin bot with:
    - Async I/O for performance
    - Regime-aware scoring
    - Safety gates
    - Smart cooldowns
    """
    
    def __init__(self):
        self.helius = HeliusClient()
        self.market = MarketClient()
        self.seen_mints_cache: Set[str] = set()
        self.cache_refresh_time = time.time()
        
    async def cleanup(self):
        """Cleanup resources"""
        await self.helius.close()
        await self.market.close()
    
    def should_process_mint(self, mint: str, age_min: float) -> bool:
        """Quick pre-filter before expensive API calls"""
        # Already in cache from this run
        if mint in self.seen_mints_cache:
            return False
        
        # Age check
        if age_min and age_min > CFG.MAX_AGE_MIN:
            return False
        
        return True
    
    def determine_min_liq(self, age_min: float) -> float:
        """Dynamic liquidity threshold based on age"""
        if age_min is None:
            return CFG.MIN_LIQ_USD_BASE
        
        # Very fresh (< 6 min): allow $2.5k
        if age_min <= 6:
            return 2500
        # Fresh (6-12 min): $5k
        elif age_min <= 12:
            return 5000
        # Young (12-30 min): full threshold
        else:
            return CFG.MIN_LIQ_USD_BASE
    
    async def process_mint(self, mint: str, tx_age: float) -> bool:
        """
        Process a single mint through the full pipeline.
        Returns True if posted.
        """
        # Fetch market data
        features = await self.market.fetch_market(mint)
        if not features:
            return False
        
        # Store token info
        store.upsert_token(features['mint'], features['symbol'])
        if features.get('pair_address'):
            store.upsert_pair(features['pair_address'], features['mint'])
        
        # Calculate effective age
        ds_age = features.get("age_min")
        age_eff = tx_age if ds_age is None else min(ds_age, tx_age)
        features["age_min"] = age_eff
        
        # Quick age filter
        if age_eff > CFG.MAX_AGE_MIN:
            return False
        
        # Determine regime
        regime = determine_regime(age_eff)
        if regime == "OLD":
            return False
        
        # Dynamic liquidity threshold
        min_liq = self.determine_min_liq(age_eff)
        
        # Run safety checks
        should_reject, risk_flags = run_all_safety_checks(features, min_liq)
        if should_reject:
            print(f"  ✗ {features['symbol']} rejected: {', '.join(risk_flags)}")
            return False
        
        # Calculate score
        score, breakdown, regime = score_token(features)
        
        # Check minimum score for regime
        min_score = CFG.MIN_SCORE_FRESH if regime == "FRESH" else CFG.MIN_SCORE_YOUNG
        if score < min_score:
            print(f"  ✗ {features['symbol']} score {score} < {min_score} ({regime})")
            return False
        
        # Check if we should post (cooldown + score improvement)
        can_post, last_score = store.should_repost(
            features['mint'],
            score,
            CFG.SCORE_REPOST_BUMP,
            CFG.MINT_REPOST_COOLDOWN
        )
        
        if not can_post:
            print(f"  ✗ {features['symbol']} in cooldown (last: {last_score})")
            return False
        
        # Calculate risk score
        risk_score = calculate_risk_score(risk_flags)
        
        # Store signal
        signal_id = store.insert_signal(
            features.get('pair_address', features['mint']),
            features['mint'],
            features,
            score,
            regime,
            risk_flags,
            risk_score
        )
        
        # Post to Discord
        post_signal(features, score, breakdown, regime, risk_flags, risk_score)
        
        # Mark as posted
        store.mark_posted(signal_id, features['mint'], score, CFG.MINT_REPOST_COOLDOWN)
        
        print(f"  ✅ POSTED: {features['symbol']} score={score} regime={regime} risk={risk_score} (sid={signal_id})")
        
        return True
    
    async def tick(self):
        """Single polling iteration"""
        try:
            # Get recent signatures
            signatures = await self.helius.get_recent_signatures(limit=100)
            print(f"\n[Tick] Got {len(signatures)} Raydium signatures")
            
            posted_this_tick = 0
            checked = 0
            
            # Process each signature
            for sig_info in signatures:
                if posted_this_tick >= 3:
                    break
                
                sig = sig_info["signature"]
                
                # Check if seen
                if store.is_signature_seen(sig):
                    continue
                store.mark_signature_seen(sig)
                
                # Get transaction
                tx = await self.helius.get_transaction(sig)
                if not tx:
                    continue
                
                # Extract mints
                mints_with_ts = extract_mints_from_tx(tx)
                if not mints_with_ts:
                    continue
                
                # Calculate tx age
                tx_ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)
                tx_age = (datetime.now(timezone.utc) - tx_ts).total_seconds() / 60.0
                
                # Process each mint
                for mint, _ in mints_with_ts:
                    if posted_this_tick >= 3:
                        break
                    
                    # Quick pre-filter
                    if not self.should_process_mint(mint, tx_age):
                        continue
                    
                    # Add to cache
                    self.seen_mints_cache.add(mint)
                    checked += 1
                    
                    # Process through full pipeline
                    posted = await self.process_mint(mint, tx_age)
                    if posted:
                        posted_this_tick += 1
            
            print(f"[Summary] Checked {checked} mints, posted {posted_this_tick}")
            
            # Refresh cache every 15 minutes
            if time.time() - self.cache_refresh_time > 900:
                self.seen_mints_cache.clear()
                self.cache_refresh_time = time.time()
                print("[Cache] Refreshed mint cache")
            
        except Exception as e:
            print(f"[ERROR] {e}")
            import traceback
            traceback.print_exc()
    
    async def run(self):
        """Main loop"""
        print("=" * 80)
        print("🚀 ADVANCED MEMEBOT v2.0")
        print("=" * 80)
        print(f"DRY_RUN: {CFG.DRY_RUN}")
        print(f"Poll Interval: {CFG.POLL_SECONDS}s")
        print(f"Fresh Regime: ≤{CFG.FRESH_MAX_AGE}m (min score: {CFG.MIN_SCORE_FRESH})")
        print(f"Young Regime: {CFG.FRESH_MAX_AGE}-{CFG.YOUNG_MAX_AGE}m (min score: {CFG.MIN_SCORE_YOUNG})")
        print(f"Cooldown: {CFG.MINT_REPOST_COOLDOWN}m between reposts")
        print(f"Safety: {'SKIP' if CFG.SKIP_MINT_AUTHORITY else 'WARN'} mint auth, {'SKIP' if CFG.SKIP_FREEZE_AUTHORITY else 'WARN'} freeze auth")
        print("=" * 80)
        
        try:
            while True:
                await self.tick()
                await asyncio.sleep(CFG.POLL_SECONDS)
                
        except KeyboardInterrupt:
            print("\n\n[Shutdown] Stopping bot...")
        finally:
            await self.cleanup()
            print("[Shutdown] Cleanup complete")

async def main():
    bot = AdvancedMemeBot()
    await bot.run()

if __name__ == "__main__":
    asyncio.run(main())

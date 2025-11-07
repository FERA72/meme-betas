# runner.py - BETA 2.0 Main Runner - IMPROVED
import asyncio
import time
import json
import logging
from datetime import datetime, timezone

from core import config as CFG
from core.helius import HeliusClient, extract_mints_from_tx
from core.market import MarketClient  
from core.scoring import score_token, determine_regime, check_winner_candidate, calculate_risk_penalties
from core.safety import run_all_safety_checks, calculate_risk_score
from core.notifier import post_signal
from core.ml_logger import log_ml_signal
from core import store
from core.utils import TokenCache, RateLimiter

# Setup logging
logging.basicConfig(
    level=getattr(logging, CFG.LOG_LEVEL),
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MemeBot:
    """BETA 2.0 - Professional Meme Token Scanner"""
    
    def __init__(self):
        self.helius = HeliusClient()
        self.market = MarketClient()
        
        # Professional caching and rate limiting
        self.token_cache = TokenCache(CFG.CACHE_TTL_SECONDS)
        self.rate_limiter = RateLimiter(
            CFG.MAX_CONCURRENT_DEXSCREENER,
            CFG.DEXSCREENER_BACKOFF_BASE
        )
        
        self.seen_mints_session = set()
        self.cache_refresh_time = time.time()
        
        self.stats = {
            "ticks": 0,
            "tokens_checked": 0,
            "tokens_posted": 0,
            "tokens_rejected_age": 0,
            "tokens_rejected_score": 0,
            "tokens_rejected_safety": 0,
            "tokens_in_cooldown": 0,
            "winners_found": 0
        }
    
    async def cleanup(self):
        await self.helius.close()
        await self.market.close()
    
    async def process_mint(self, mint: str, tx_age: float) -> bool:
        """Process mint through complete pipeline"""
        # Fetch market data with rate limiting
        features = await self.rate_limiter.execute(
            self.market.fetch_market(mint),
            key=mint
        )
        
        if not features:
            return False
        
        # Calculate effective age
        # Use minimum of DexScreener age and transaction age (most conservative)
        ds_age = features.get("age_min")
        age_eff = tx_age if ds_age is None else min(ds_age, tx_age)
        features["age_min"] = age_eff
        
        # Determine regime
        regime = determine_regime(age_eff)
        if regime == "OLD":
            self.stats["tokens_rejected_age"] += 1
            logger.debug(f"  ✗ {features['symbol']} - Too old ({age_eff:.1f}m)")
            return False
        
        # Run safety gates
        should_reject, safety_results = await run_all_safety_checks(
            await self.helius.get_session(),
            features
        )
        
        if should_reject:
            self.stats["tokens_rejected_safety"] += 1
            logger.info(f"  ✗ {features['symbol']} - Failed safety gates")
            return False
        
        # Update features
        features["pool_count"] = safety_results["pool_count"]
        features["top5_pct"] = safety_results["top5_pct"]
        
        # Calculate score
        score, breakdown, regime = score_token(features, safety_results)
        risk_penalty, risk_flags = calculate_risk_penalties(features, safety_results)
        
        # Check minimum score
        min_score = CFG.MIN_SCORE_FRESH if regime == "FRESH" else CFG.MIN_SCORE_YOUNG
        if score < min_score:
            self.stats["tokens_rejected_score"] += 1
            logger.debug(f"  ✗ {features['symbol']} - Score {score:.1f} < {min_score} ({regime})")
            return False
        
        # Check cache - SMART REPOSTING LOGIC
        # Only repost if:
        # 1. First time seeing it, OR
        # 2. Score improved by +8 points, OR
        # 3. Became a winner candidate, OR
        # 4. Cache TTL expired (10 minutes)
        pair = features.get("pair_address", mint)
        
        # Check if winner
        is_winner, winner_signals = check_winner_candidate(features, safety_results)
        
        # If it's a winner NOW but wasn't posted as winner before, allow repost
        should_post = self.token_cache.should_process(
            mint, pair, score,
            CFG.MIN_REPOST_SCORE_DELTA,
            CFG.MIN_REPOST_COOLDOWN_SEC
        )
        
        if not should_post and not is_winner:
            self.stats["tokens_in_cooldown"] += 1
            logger.debug(f"  ✗ {features['symbol']} - In cooldown (score: {score:.1f})")
            return False
        
        risk_score = calculate_risk_score(risk_flags)
        
        # Post to Discord
        await post_signal(
            features, score, breakdown, regime,
            risk_flags, risk_score, is_winner, winner_signals
        )

        # Log ML-ready snapshot (JSONL)
        try:
            log_ml_signal(
                features=features,
                score=score,
                breakdown=breakdown,
                regime=regime,
                safety_results=safety_results,
                risk_score=risk_score,
                is_winner=is_winner,
            )
        except Exception:
            # Do not block pipeline on logging failure
            logger.debug("ML logging failed", exc_info=True)

        # Update stats
        self.stats["tokens_posted"] += 1
        if is_winner:
            self.stats["winners_found"] += 1
        
        winner_badge = "🏆" if is_winner else ""
        logger.info(f"  ✅ POSTED: {features['symbol']} {winner_badge} score={score:.1f} age={age_eff:.1f}m")
        
        return True
    
    async def tick(self):
        """Single polling iteration"""
        try:
            signatures = await self.helius.get_recent_signatures(
                limit=CFG.MAX_SIGNATURES_PER_POLL
            )
            
            logger.info(f"\n[Tick #{self.stats['ticks']}] Got {len(signatures)} signatures")
            
            posted = 0
            checked = 0
            
            for sig_info in signatures:
                if posted >= 3:
                    break
                
                sig = sig_info["signature"]
                
                if store.is_signature_seen(sig):
                    continue
                store.mark_signature_seen(sig)
                
                tx = await self.helius.get_transaction(sig)
                if not tx:
                    continue
                
                mints_with_ts = extract_mints_from_tx(tx)
                if not mints_with_ts:
                    continue
                
                tx_ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)
                tx_age = (datetime.now(timezone.utc) - tx_ts).total_seconds() / 60.0
                
                for mint, _ in mints_with_ts:
                    if posted >= 3:
                        break
                    
                    if mint in self.seen_mints_session:
                        continue
                    
                    if tx_age > CFG.MAX_AGE_MIN:
                        continue
                    
                    self.seen_mints_session.add(mint)
                    checked += 1
                    self.stats["tokens_checked"] += 1
                    
                    if await self.process_mint(mint, tx_age):
                        posted += 1
            
            # Enhanced summary with rejection reasons
            logger.info(
                f"[Summary] Checked: {checked}, Posted: {posted} | "
                f"Rejected: age={self.stats['tokens_rejected_age']}, "
                f"score={self.stats['tokens_rejected_score']}, "
                f"safety={self.stats['tokens_rejected_safety']}, "
                f"cooldown={self.stats['tokens_in_cooldown']}"
            )
            
            # Refresh cache every 15 minutes
            if time.time() - self.cache_refresh_time > 900:
                self.seen_mints_session.clear()
                self.token_cache.cleanup()
                self.cache_refresh_time = time.time()
                logger.info("[Cache] Refreshed")
            
            self.stats["ticks"] += 1
            
        except Exception as e:
            logger.error(f"[ERROR] {e}", exc_info=True)
    
    async def run(self):
        """Main loop"""
        print("=" * 80)
        print("🚀 MEME TOKEN SCANNER - BETA 2.0")
        print("=" * 80)
        print(f"Fresh: ≤{CFG.FRESH_MAX_AGE}m (score≥{CFG.MIN_SCORE_FRESH})")
        print(f"Young: {CFG.FRESH_MAX_AGE}-{CFG.YOUNG_MAX_AGE}m (score≥{CFG.MIN_SCORE_YOUNG})")
        print(f"Winner Mode: {'ON' if CFG.WINNER_MODE_ENABLED else 'OFF'}")
        print(f"Cache: {CFG.CACHE_TTL_SECONDS}s TTL, +{CFG.MIN_REPOST_SCORE_DELTA} score to repost")
        print("=" * 80)
        
        try:
            while True:
                await self.tick()
                await asyncio.sleep(CFG.POLL_SECONDS)
        except KeyboardInterrupt:
            print("\n[Shutdown]")
        finally:
            await self.cleanup()
            print(f"\nFinal Stats:")
            print(f"  Ticks: {self.stats['ticks']}")
            print(f"  Tokens Checked: {self.stats['tokens_checked']}")
            print(f"  Tokens Posted: {self.stats['tokens_posted']}")
            print(f"  Winners Found: {self.stats['winners_found']}")
            print(f"  Rejected - Age: {self.stats['tokens_rejected_age']}")
            print(f"  Rejected - Score: {self.stats['tokens_rejected_score']}")
            print(f"  Rejected - Safety: {self.stats['tokens_rejected_safety']}")
            print(f"  In Cooldown: {self.stats['tokens_in_cooldown']}")


async def main():
    bot = MemeBot()
    await bot.run()


if __name__ == "__main__":
    asyncio.run(main())

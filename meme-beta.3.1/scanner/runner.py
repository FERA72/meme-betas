# scanner/runner.py
# Main Scanner Runner - Integrated with Beta.3.1's Database
import asyncio
import time
import logging
from datetime import datetime, timezone
from typing import Set

from .helius import HeliusClient, extract_mints_from_tx
from .market import MarketClient
from .discover import DiscoverClient
from .birdeye import BirdEyeClient
from .scoring import (
    score_token,
    determine_regime,
    check_winner_candidate,
    calculate_risk_penalties,
)
from .safety import run_all_safety_checks, calculate_risk_score
from .utils import TokenCache, RateLimiter
from . import config as CFG

# Import Beta.3.1 database module
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from db import database as db

logger = logging.getLogger(__name__)

class ScannerRunner:
    """Beta.3.1 Scanner - writes directly to PostgreSQL database"""
    
    def __init__(self):
        self.helius = HeliusClient()
        self.birdeye = BirdEyeClient(CFG.BIRDEYE_API_KEY) if CFG.BIRDEYE_API_KEY else None
        self.market = MarketClient(birdeye_client=self.birdeye)
        self.discover = DiscoverClient() if CFG.DISCOVER_ENABLED else None
        self.pump_program_ids = set(CFG.PUMP_FUN_PROGRAM_IDS)
        self.scan_program_ids = list(dict.fromkeys(CFG.SCAN_PROGRAM_IDS or [CFG.RAYDIUM_PROGRAM_ID]))
        
        # Professional caching and rate limiting
        self.token_cache = TokenCache(CFG.CACHE_TTL_SECONDS)
        self.rate_limiter = RateLimiter(
            CFG.MAX_CONCURRENT_DEXSCREENER,
            CFG.DEXSCREENER_BACKOFF_BASE
        )
        
        self.seen_mints_session: Set[str] = set()
        self.seen_signatures: Set[str] = set()
        self.discover_seen_mints: Set[str] = set()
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
        """Cleanup resources"""
        await self.helius.close()
        await self.market.close()
        if self.birdeye:
            await self.birdeye.close()
        if self.discover:
            await self.discover.close()
    
    async def save_to_database(self, features: dict, score: float, breakdown: dict, 
                               regime: str, safety_results: dict, risk_score: str, 
                               is_winner: bool):
        """Save signal to database"""
        try:
            # Prepare coin data
            coin_data = {
                'symbol': features.get('symbol'),
                'mint': features.get('mint'),
                'pair_address': features.get('pair_address'),
                'deployer': features.get('deployer', ''),
                'discovered_at': datetime.now(timezone.utc)
            }
            
            # Prepare feature data
            feature_data = {
                'liq_usd': features.get('liq_usd', 0),
                'fdv': features.get('fdv', 0),
                'market_cap': features.get('market_cap', 0),
                'fdv_to_liq': features.get('fdv_to_liq', 0),
                'price_usd': features.get('price_usd', 0),
                'age_min': features.get('age_min', 0),
                'vol_5m_usd': features.get('vol_5m_usd', 0),
                'vol_15m_usd': features.get('vol_15m_usd', 0),
                'vol_1h_usd': features.get('vol_1h_usd', 0),
                'vol_24h_usd': features.get('vol_24h_usd', 0),
                'vol_pulse_15m': features.get('vol_pulse_15m', 0),
                'vol_to_liq_24h': features.get('vol_to_liq_24h', 0),
                'buys_5m': features.get('buys_5m', 0),
                'sells_5m': features.get('sells_5m', 0),
                'buys_1h': features.get('buys_1h', 0),
                'sells_1h': features.get('sells_1h', 0),
                'buys_24h': features.get('buys_24h', 0),
                'sells_24h': features.get('sells_24h', 0),
                'buy_sell_ratio_tx': features.get('buy_sell_ratio_tx', 0),
                'price_change_5m': features.get('price_change_5m', 0),
                'price_change_1h': features.get('price_change_1h', 0),
                'price_change_24h': features.get('price_change_24h', 0),
                'holders': features.get('holders', 0),
                'holders_delta_15m': features.get('holders_delta_15m', 0),
                'holders_delta_60m': features.get('holders_delta_60m', 0),
                'top5_pct': features.get('top5_pct', 0),
                'pool_count': features.get('pool_count', 1),
                'score': score,
                'regime': regime,
                'is_winner': is_winner,
                'risk_score': risk_score,
                'created_at': datetime.now(timezone.utc)
            }
            
            # Save to database
            conn = db.get_connection()
            cursor = conn.cursor()
            
            # Insert coin if not exists
            cursor.execute("""
                INSERT INTO coins (symbol, mint, pair_address, deployer, discovered_at)
                VALUES (%(symbol)s, %(mint)s, %(pair_address)s, %(deployer)s, %(discovered_at)s)
                ON CONFLICT (mint) DO NOTHING
                RETURNING id
            """, coin_data)
            
            result = cursor.fetchone()
            if result:
                coin_id = result[0]
            else:
                # Get existing coin_id
                cursor.execute("SELECT id FROM coins WHERE mint = %s", (features.get('mint'),))
                coin_id = cursor.fetchone()[0]
            
            # Insert features
            feature_data['coin_id'] = coin_id
            
            cursor.execute("""
                INSERT INTO token_features (
                    coin_id, liq_usd, fdv, market_cap, fdv_to_liq, price_usd, age_min,
                    vol_5m_usd, vol_15m_usd, vol_1h_usd, vol_24h_usd, vol_pulse_15m, vol_to_liq_24h,
                    buys_5m, sells_5m, buys_1h, sells_1h, buys_24h, sells_24h, buy_sell_ratio_tx,
                    price_change_5m, price_change_1h, price_change_24h,
                    holders, holders_delta_15m, holders_delta_60m, top5_pct, pool_count,
                    score, regime, is_winner, risk_score, created_at
                ) VALUES (
                    %(coin_id)s, %(liq_usd)s, %(fdv)s, %(market_cap)s, %(fdv_to_liq)s, %(price_usd)s, %(age_min)s,
                    %(vol_5m_usd)s, %(vol_15m_usd)s, %(vol_1h_usd)s, %(vol_24h_usd)s, %(vol_pulse_15m)s, %(vol_to_liq_24h)s,
                    %(buys_5m)s, %(sells_5m)s, %(buys_1h)s, %(sells_1h)s, %(buys_24h)s, %(sells_24h)s, %(buy_sell_ratio_tx)s,
                    %(price_change_5m)s, %(price_change_1h)s, %(price_change_24h)s,
                    %(holders)s, %(holders_delta_15m)s, %(holders_delta_60m)s, %(top5_pct)s, %(pool_count)s,
                    %(score)s, %(regime)s, %(is_winner)s, %(risk_score)s, %(created_at)s
                )
            """, feature_data)
            
            conn.commit()
            cursor.close()
            conn.close()
            
            logger.info(f"✅ Saved {features['symbol']} to database")
            
        except Exception as e:
            logger.error(f"Database save failed: {e}")
            import traceback
            traceback.print_exc()
    
    async def process_mint(self, mint: str, tx_age: float, source_key: str = "unknown") -> bool:
        """Process mint through complete pipeline"""
        # Fetch market data with rate limiting
        features = await self.rate_limiter.execute(
            self.market.fetch_market(mint),
            key=mint
        )
        
        if not features:
            return False
        
        # Calculate effective age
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
        _, risk_flags = calculate_risk_penalties(features, safety_results)
        
        # Check minimum score
        min_score = CFG.MIN_SCORE_FRESH if regime == "FRESH" else CFG.MIN_SCORE_YOUNG
        if score < min_score:
            self.stats["tokens_rejected_score"] += 1
            logger.debug(f"  ✗ {features['symbol']} - Score {score:.1f} < {min_score}")
            return False
        
        # Check cache
        pair = features.get("pair_address", mint)
        is_winner, winner_signals = check_winner_candidate(features, safety_results)
        
        should_post = self.token_cache.should_process(
            mint, pair, score,
            CFG.MIN_REPOST_SCORE_DELTA,
            CFG.MIN_REPOST_COOLDOWN_SEC
        )
        
        if not should_post and not is_winner:
            self.stats["tokens_in_cooldown"] += 1
            return False
        
        risk_score = calculate_risk_score(risk_flags)
        
        # Save to database instead of Discord
        await self.save_to_database(
            features, score, breakdown, regime,
            safety_results, risk_score, is_winner
        )
        
        self.stats["tokens_posted"] += 1
        if is_winner:
            self.stats["winners_found"] += 1

        winner_badge = "🏆" if is_winner else ""
        logger.info(f"  ✅ SAVED: {features['symbol']} {winner_badge} score={score:.1f} age={age_eff:.1f}m")

        return True

    async def _process_discover_candidates(
        self,
        posted: int,
        checked: int,
        per_program_posted: dict,
        discover_limit: int,
        total_limit: int,
    ) -> tuple[int, int]:
        """Process additional mints from DexScreener discover feed"""
        if not self.discover or not CFG.DISCOVER_ENABLED:
            return posted, checked
        
        remaining = total_limit - posted
        if remaining <= 0:
            return posted, checked
        
        pairs = await self.discover.fetch_recent(CFG.DISCOVER_LIMIT)
        if not pairs:
            return posted, checked
        
        now = datetime.now(timezone.utc)
        candidates = []
        for pair in pairs:
            base = pair.get("baseToken") or {}
            mint = base.get("address")
            created_ms = pair.get("pairCreatedAt")
            if not mint or not created_ms:
                continue
            if mint in self.seen_mints_session or mint in self.discover_seen_mints:
                continue
            created_ts = datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
            age_min = (now - created_ts).total_seconds() / 60.0
            if age_min > CFG.DISCOVER_MAX_AGE_MIN:
                continue
            self.discover_seen_mints.add(mint)
            candidates.append((mint, age_min))
        
        for mint, age_min in candidates:
            if posted >= total_limit:
                break
            if per_program_posted.get("discover", 0) >= discover_limit:
                break
            if mint in self.seen_mints_session:
                continue
            self.seen_mints_session.add(mint)
            checked += 1
            self.stats["tokens_checked"] += 1
            if await self.process_mint(mint, age_min, source_key="discover"):
                per_program_posted["discover"] = per_program_posted.get("discover", 0) + 1
                posted += 1
        
        return posted, checked
    
    async def tick(self):
        """Single polling iteration"""
        try:
            signature_tasks = [
                self.helius.get_recent_signatures(pid, limit=CFG.MAX_SIGNATURES_PER_POLL)
                for pid in self.scan_program_ids
            ]
            signature_results = await asyncio.gather(*signature_tasks, return_exceptions=False)
            signatures = []
            for program_id, program_signatures in zip(self.scan_program_ids, signature_results):
                if not isinstance(program_signatures, list):
                    continue
                for sig in program_signatures:
                    if not isinstance(sig, dict):
                        continue
                    entry = dict(sig)
                    entry["_program_id"] = program_id
                    signatures.append(entry)
            signatures.sort(key=lambda s: s.get("blockTime", 0), reverse=True)

            logger.info(f"\n[Tick #{self.stats['ticks']}] Got {len(signatures)} signatures from {len(self.scan_program_ids)} programs")

            posted = 0
            checked = 0
            per_program_default = max(0, CFG.NON_PUMP_FUN_TOKENS_PER_PROGRAM)
            pump_limit = max(per_program_default, CFG.PUMP_FUN_TOKENS_PER_PROGRAM)
            per_program_limits = {}
            for pid in self.scan_program_ids:
                if pid in self.pump_program_ids:
                    per_program_limits[pid] = pump_limit
                else:
                    per_program_limits[pid] = per_program_default
            per_program_posted = {pid: 0 for pid in per_program_limits}
            discover_limit = per_program_default
            total_limit = sum(per_program_limits.values()) + discover_limit

            for sig_info in signatures:
                if posted >= total_limit:
                    break

                program_id = sig_info.get("_program_id") or self.scan_program_ids[0]
                limit = per_program_limits.get(program_id, per_program_default)
                if limit <= 0:
                    continue
                if per_program_posted.get(program_id, 0) >= limit:
                    continue

                sig = sig_info.get("signature")
                if not sig:
                    continue

                if sig in self.seen_signatures:
                    continue
                self.seen_signatures.add(sig)

                tx = await self.helius.get_transaction(sig)
                if not tx:
                    continue

                mints_with_ts = extract_mints_from_tx(tx)
                if not mints_with_ts:
                    continue

                tx_ts = datetime.fromtimestamp(tx.get("blockTime", 0), tz=timezone.utc)
                tx_age = (datetime.now(timezone.utc) - tx_ts).total_seconds() / 60.0

                for mint, _ in mints_with_ts:
                    if posted >= total_limit:
                        break

                    if mint in self.seen_mints_session:
                        continue

                    if tx_age > CFG.MAX_AGE_MIN:
                        continue

                    self.seen_mints_session.add(mint)
                    checked += 1
                    self.stats["tokens_checked"] += 1

                    if await self.process_mint(mint, tx_age, source_key=program_id):
                        posted += 1
                        per_program_posted[program_id] = per_program_posted.get(program_id, 0) + 1

            posted, checked = await self._process_discover_candidates(
                posted,
                checked,
                per_program_posted,
                discover_limit,
                total_limit,
            )
            
            logger.info(
                f"[Summary] Checked: {checked}, Saved: {posted} | "
                f"Rejected: age={self.stats['tokens_rejected_age']}, "
                f"score={self.stats['tokens_rejected_score']}, "
                f"safety={self.stats['tokens_rejected_safety']}"
            )
            per_program_posted.setdefault("discover", 0)
            if any(per_program_posted.values()):
                summary_parts = []
                for pid, count in per_program_posted.items():
                    if not count:
                        continue
                    if pid == "discover":
                        label = "discover"
                    elif pid in self.pump_program_ids:
                        label = "pump"
                    else:
                        label = pid[:6]
                    summary_parts.append(f"{label}:{count}")
                logger.info(f"[Per-Program Saves] {', '.join(summary_parts)}")

            # Refresh cache every 15 minutes
            if time.time() - self.cache_refresh_time > 900:
                self.seen_mints_session.clear()
                self.discover_seen_mints.clear()
                self.token_cache.cleanup()
                self.cache_refresh_time = time.time()
                logger.info("[Cache] Refreshed")

            self.stats["ticks"] += 1

        except Exception as e:
            logger.error(f"[ERROR] {e}", exc_info=True)

    async def run(self):
        """Main loop"""
        print("=" * 80)
        print("🚀 MEME TOKEN SCANNER - BETA 3.1 INTEGRATED")
        print("=" * 80)
        print(f"Fresh: ≤{CFG.FRESH_MAX_AGE}m (score≥{CFG.MIN_SCORE_FRESH})")
        print(f"Young: {CFG.FRESH_MAX_AGE}-{CFG.YOUNG_MAX_AGE}m (score≥{CFG.MIN_SCORE_YOUNG})")
        print(f"Winner Mode: {'ON' if CFG.WINNER_MODE_ENABLED else 'OFF'}")
        print(f"Writing to: PostgreSQL database")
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
            print(f"  Tokens Saved: {self.stats['tokens_posted']}")
            print(f"  Winners Found: {self.stats['winners_found']}")

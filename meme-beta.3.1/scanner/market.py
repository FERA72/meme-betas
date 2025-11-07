# scanner/market.py
# Market data client for DexScreener
import aiohttp
from typing import Dict, Optional, List
from datetime import datetime, timezone
from . import config as CFG
from .utils import safe_divide, safe_float, safe_int
from .birdeye import BirdEyeClient
import logging

logger = logging.getLogger(__name__)


class MarketClient:
    """Enhanced DexScreener client with rate limiting"""
    
    def __init__(self, birdeye_client: Optional[BirdEyeClient] = None):
        self.session: Optional[aiohttp.ClientSession] = None
        self._allowed_dex_ids = {dex.lower() for dex in CFG.ALLOWED_DEX_IDS}
        self.birdeye = birdeye_client
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=20)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def fetch_market(self, mint: str) -> Optional[Dict]:
        """Fetch comprehensive market data from DexScreener across Solana pools"""
        if mint == CFG.SOL_MINT_ADDRESS:
            logger.debug("Skipping SOL mint from market fetch")
            return None
        
        session = await self.get_session()
        url = f"{CFG.DEXSCREENER_BASE}/tokens/{mint}"
        
        try:
            async with session.get(url) as response:
                if response.status != 200:
                    logger.warning(f"DexScreener returned {response.status} for mint {mint}")
                    return None
                
                data = await response.json()
        except Exception as exc:
            logger.error(f"Market fetch failed for mint {mint}: {exc}")
            return None
        
        pairs = data.get("pairs") or []
        if not pairs:
            logger.info(f"No pools found on DexScreener for mint {mint}")
            return None
        
        solana_pairs = [
            pair for pair in pairs
            if (pair.get("chainId") or "").lower() == "solana"
        ]
        
        eligible_pairs = [
            pair for pair in solana_pairs
            if (pair.get("dexId") or "").lower() in self._allowed_dex_ids
        ]
        
        if not eligible_pairs:
            if solana_pairs:
                fallback_dexes = { (p.get("dexId") or "unknown").lower() for p in solana_pairs }
                logger.debug(
                    "No allow-listed pools for mint %s; falling back to Solana pools from %s",
                    mint,
                    ", ".join(sorted(fallback_dexes))
                )
                eligible_pairs = solana_pairs
            else:
                logger.info(f"No Solana pools for mint {mint}")
                return None
        
        normalized_pools = [self._normalize_pool(pair, mint) for pair in eligible_pairs]
        normalized_pools = [pool for pool in normalized_pools if pool["pair_address"]]
        
        if not normalized_pools:
            logger.info(f"Eligible pools missing addresses for mint {mint}")
            return None
        
        total_liq_usd = sum(pool["liq_usd"] for pool in normalized_pools)
        
        selector = (CFG.PRIMARY_PAIR_SELECTOR or "liq_usd").lower()
        primary_pool = self._select_primary_pool(normalized_pools, selector)
        
        if not primary_pool:
            logger.info(f"No primary pool identified for mint {mint} using selector {selector}")
            return None
        
        if primary_pool["liq_usd"] < CFG.PRIMARY_MIN_LIQ_USD:
            logger.info(
                "Primary pool below minimum liquidity for mint %s: %.2f < %.2f",
                mint,
                primary_pool["liq_usd"],
                CFG.PRIMARY_MIN_LIQ_USD,
            )
            return None
        
        pool_count = len(normalized_pools)
        liq_dominance_pct = 0.0
        if total_liq_usd > 0:
            liq_dominance_pct = safe_divide(primary_pool["liq_usd"], total_liq_usd, 0.0) * 100.0
        
        other_pools = [
            {
                "dex_id": pool["dex_id"],
                "pair_address": pool["pair_address"],
                "liq_usd": pool["liq_usd"]
            }
            for pool in sorted(
                (p for p in normalized_pools if p["pair_address"] != primary_pool["pair_address"]),
                key=lambda p: p["liq_usd"],
                reverse=True,
            )
        ]
        
        features = dict(primary_pool)
        features["pool_count"] = pool_count
        features["total_liq_usd"] = total_liq_usd
        features["liq_dominance_pct"] = liq_dominance_pct
        features["other_pools"] = other_pools

        await self._apply_birdeye_overrides(features, mint)
        
        return features
    
    def _select_primary_pool(self, pools: List[Dict], selector: str) -> Optional[Dict]:
        """Select the primary pool based on configured strategy"""
        if not pools:
            return None
        
        if selector == "vol_24h":
            return max(pools, key=lambda p: p.get("vol_24h_usd", 0.0), default=None)
        
        if selector == "fdv_to_liq":
            positive = [p for p in pools if p.get("fdv_to_liq", 0.0) > 0]
            target = positive or pools
            return min(target, key=lambda p: p.get("fdv_to_liq", float("inf")), default=None)
        
        # Default: pick highest liquidity
        return max(pools, key=lambda p: p.get("liq_usd", 0.0), default=None)
    
    def _normalize_pool(self, pair: Dict, mint: str) -> Dict:
        """Extract and normalize feature set from DexScreener pair data"""
        base = pair.get("baseToken") or {}
        liq = pair.get("liquidity") or {}
        vol = pair.get("volume") or {}
        txns = pair.get("txns") or {}
        price_change = pair.get("priceChange") or {}
        
        dex_id = (pair.get("dexId") or "unknown").lower()
        symbol = base.get("symbol") or "UNKNOWN"
        mint_addr = base.get("address") or mint
        pair_addr = pair.get("pairAddress")
        pair_url = pair.get("url")
        
        liq_usd = safe_float(liq.get("usd"))
        fdv = safe_float(pair.get("fdv"))
        market_cap = safe_float(pair.get("marketCap"))
        price_usd = safe_float(pair.get("priceUsd"))
        fdv_to_liq = safe_divide(fdv, liq_usd)
        
        age_min = None
        created_ms = safe_float(pair.get("pairCreatedAt"))
        if created_ms:
            ts = datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
            age_min = (datetime.now(timezone.utc) - ts).total_seconds() / 60.0
        
        vol_m5 = safe_float(vol.get("m5"))
        vol_h1 = safe_float(vol.get("h1"))
        vol_h24 = safe_float(vol.get("h24"))
        vol_15m_approx = vol_m5 * 3
        vol_pulse_15m = safe_divide(vol_15m_approx, liq_usd)
        vol_to_liq_24h = safe_divide(vol_h24, liq_usd)
        
        m5_txns = txns.get("m5") or {}
        h1_txns = txns.get("h1") or {}
        h24_txns = txns.get("h24") or {}
        
        buys_5m = safe_int(m5_txns.get("buys"))
        sells_5m = safe_int(m5_txns.get("sells"))
        buys_1h = safe_int(h1_txns.get("buys"))
        sells_1h = safe_int(h1_txns.get("sells"))
        buys_24h = safe_int(h24_txns.get("buys"))
        sells_24h = safe_int(h24_txns.get("sells"))
        
        total_buys = buys_5m + buys_1h
        total_sells = max(sells_5m + sells_1h, 1)
        buy_sell_ratio_tx = min(safe_divide(total_buys, total_sells, 1.0), 3.0)
        
        price_change_5m = safe_float(price_change.get("m5"))
        price_change_1h = safe_float(price_change.get("h1"))
        price_change_24h = safe_float(price_change.get("h24"))
        
        holders = 0
        holders_delta_15m = 0
        holders_delta_60m = 0
        top5_pct = 30.0
        deployer = ""
        total_supply = 1_000_000_000
        
        return {
            # Basic info
            "dex_id": dex_id,
            "symbol": symbol,
            "mint": mint_addr,
            "pair_address": pair_addr,
            "pair_url": pair_url,
            "deployer": deployer,
            "total_supply": total_supply,
            
            # Core metrics
            "liq_usd": liq_usd,
            "fdv": fdv,
            "market_cap": market_cap,
            "fdv_to_liq": fdv_to_liq,
            "price_usd": price_usd,
            "age_min": age_min,
            
            # Volume metrics
            "vol_5m_usd": vol_m5,
            "vol_15m_usd": vol_15m_approx,
            "vol_1h_usd": vol_h1,
            "vol_24h_usd": vol_h24,
            "vol_pulse_15m": vol_pulse_15m,
            "vol_to_liq_24h": vol_to_liq_24h,
            
            # Transaction data
            "buys_5m": buys_5m,
            "sells_5m": sells_5m,
            "buys_1h": buys_1h,
            "sells_1h": sells_1h,
            "buys_24h": buys_24h,
            "sells_24h": sells_24h,
            "buy_sell_ratio_tx": buy_sell_ratio_tx,
            
            # Price changes
            "price_change_5m": price_change_5m,
            "price_change_1h": price_change_1h,
            "price_change_24h": price_change_24h,
            
            # Holder metrics
            "holders": holders,
            "holders_delta_15m": holders_delta_15m,
            "holders_delta_60m": holders_delta_60m,
            "top5_pct": top5_pct,
        }

    async def _apply_birdeye_overrides(self, features: Dict, mint: str):
        """Use BirdEye data (if available) to patch price/liquidity fields."""
        if not self.birdeye:
            return
        try:
            data = await self.birdeye.get_token_market_data(mint)
        except Exception as exc:
            logger.debug("BirdEye market data failed for %s: %s", mint, exc)
            return
        if not data:
            return

        price = safe_float(data.get("price"))
        if price > 0:
            features["price_usd"] = price
        liquidity = safe_float(data.get("liquidity"))
        if liquidity > 0:
            features["liq_usd"] = liquidity
        fdv = safe_float(data.get("fdv"))
        if fdv > 0:
            features["fdv"] = fdv
        market_cap = safe_float(data.get("market_cap"))
        if market_cap > 0:
            features["market_cap"] = market_cap

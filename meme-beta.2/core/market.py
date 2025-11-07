# core/market.py
# ===============================================================================
# ENHANCED MARKET DATA CLIENT
# NEW in Beta 2.0: Feature extraction with all metrics for ML
# ===============================================================================
import aiohttp
from typing import Dict, Optional
from datetime import datetime, timezone
from core import config as CFG
from core.utils import safe_divide
import logging

logger = logging.getLogger(__name__)

class MarketClient:
    """Enhanced DexScreener client with rate limiting"""
    
    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None
        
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
    
    def _to_float(self, v) -> float:
        """Safely convert to float"""
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0
    
    async def fetch_market(self, mint: str) -> Optional[Dict]:
        """
        Fetch comprehensive market data from DexScreener.
        
        NEW in Beta 2.0: Extracts ALL features needed for:
        - Regime-aware scoring
        - Winner-finder mode
        - ML training
        
        Args:
            mint: Token mint address
            
        Returns:
            Complete feature dictionary or None
        """
        session = await self.get_session()
        
        try:
            url = f"{CFG.DEXSCREENER_BASE}/tokens/{mint}"
            
            async with session.get(url) as response:
                if response.status != 200:
                    logger.warning(f"DexScreener returned {response.status} for {mint[:8]}")
                    return None
                
                data = await response.json()
                pairs = data.get("pairs") or []
                
                if not pairs:
                    return None
                
                # Filter to Raydium/Solana pairs only
                raydium_pairs = [
                    p for p in pairs
                    if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                ]
                
                if not raydium_pairs:
                    return None
                
                # Sort by liquidity, take most liquid
                raydium_pairs.sort(
                    key=lambda p: self._to_float((p.get("liquidity") or {}).get("usd")),
                    reverse=True
                )
                pair = raydium_pairs[0]
                
                # Extract all features
                features = self._extract_features(pair, mint)
                
                return features
                
        except Exception as e:
            logger.error(f"Market fetch failed for {mint[:8]}: {e}")
            return None
    
    def _extract_features(self, pair: Dict, mint: str) -> Dict:
        """
        Extract COMPLETE feature set from DexScreener pair data.
        
        NEW in Beta 2.0: Much more comprehensive than beta.1!
        """
        base = pair.get("baseToken") or {}
        liq = pair.get("liquidity") or {}
        vol = pair.get("volume") or {}
        txns = pair.get("txns") or {}
        price_change = pair.get("priceChange") or {}
        
        # === BASIC INFO ===
        symbol = base.get("symbol") or "UNKNOWN"
        mint_addr = base.get("address") or mint
        pair_addr = pair.get("pairAddress")
        pair_url = pair.get("url")
        
        # === LIQUIDITY & MARKET CAP ===
        liq_usd = self._to_float(liq.get("usd"))
        fdv = self._to_float(pair.get("fdv"))
        market_cap = self._to_float(pair.get("marketCap"))
        
        # FDV/Liq ratio (key metric!)
        fdv_to_liq = safe_divide(fdv, liq_usd)
        
        # === AGE ===
        age_min = None
        created_ms = pair.get("pairCreatedAt")
        if created_ms:
            ts = datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
            age_min = (datetime.now(timezone.utc) - ts).total_seconds() / 60.0
        
        # === VOLUME DATA ===
        vol_m5 = self._to_float(vol.get("m5"))
        vol_h1 = self._to_float(vol.get("h1"))
        vol_h24 = self._to_float(vol.get("h24"))
        
        # NEW: Volume Pulse calculations
        # Approximate 15m volume from 5m (multiply by 3)
        vol_15m_approx = vol_m5 * 3
        vol_pulse_15m = safe_divide(vol_15m_approx, liq_usd)
        vol_to_liq_24h = safe_divide(vol_h24, liq_usd)
        
        # === TRANSACTION DATA ===
        m5_txns = txns.get("m5") or {}
        h1_txns = txns.get("h1") or {}
        h24_txns = txns.get("h24") or {}
        
        buys_5m = int(m5_txns.get("buys") or 0)
        sells_5m = int(m5_txns.get("sells") or 0)
        buys_1h = int(h1_txns.get("buys") or 0)
        sells_1h = int(h1_txns.get("sells") or 0)
        buys_24h = int(h24_txns.get("buys") or 0)
        sells_24h = int(h24_txns.get("sells") or 0)
        
        # NEW: Buy/Sell Ratio (capped at 3.0)
        total_buys = buys_5m + buys_1h
        total_sells = max(sells_5m + sells_1h, 1)
        buy_sell_ratio_tx = min(safe_divide(total_buys, total_sells, 1.0), 3.0)
        
        # === PRICE DATA ===
        price_usd = self._to_float(pair.get("priceUsd"))
        price_change_5m = self._to_float(price_change.get("m5"))
        price_change_1h = self._to_float(price_change.get("h1"))
        price_change_24h = self._to_float(price_change.get("h24"))
        
        # === HOLDER DATA (Placeholders) ===
        # These would require additional APIs (Helius DAS, etc.)
        holders = 0
        holders_delta_15m = 0
        holders_delta_60m = 0
        top5_pct = 30.0  # Placeholder
        
        # === DEPLOYER DATA (Placeholder) ===
        deployer = ""  # Would extract from transaction data
        total_supply = 1_000_000_000  # Placeholder
        
        # === POOL COUNT (will be updated by safety checks) ===
        pool_count = 1
        
        return {
            # Basic info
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
            
            # NEW: Volume ratios (key for scoring!)
            "vol_pulse_15m": vol_pulse_15m,
            "vol_to_liq_24h": vol_to_liq_24h,
            
            # Transaction data
            "buys_5m": buys_5m,
            "sells_5m": sells_5m,
            "buys_1h": buys_1h,
            "sells_1h": sells_1h,
            "buys_24h": buys_24h,
            "sells_24h": sells_24h,
            
            # NEW: Buy/Sell quality metric
            "buy_sell_ratio_tx": buy_sell_ratio_tx,
            
            # Price changes
            "price_change_5m": price_change_5m,
            "price_change_1h": price_change_1h,
            "price_change_24h": price_change_24h,
            
            # Holder metrics (placeholders - need additional APIs)
            "holders": holders,
            "holders_delta_15m": holders_delta_15m,
            "holders_delta_60m": holders_delta_60m,
            "top5_pct": top5_pct,
            
            # Pool info
            "pool_count": pool_count,
        }

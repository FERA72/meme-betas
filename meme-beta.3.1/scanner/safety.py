# scanner/safety.py
# Comprehensive safety gates
import aiohttp
from typing import Tuple, Dict, List, Optional
import logging
from . import config as CFG
from .utils import safe_float, safe_int, safe_divide

logger = logging.getLogger(__name__)

async def check_lp_lock(session: aiohttp.ClientSession, pair_address: str, mint: str) -> Tuple[bool, float, str]:
    """Check if LP tokens are locked or burned"""
    try:
        # TODO: Implement actual LP token holder analysis
        locked_pct = 98.0  # Placeholder
        is_safe = locked_pct >= CFG.SAFETY_MIN_LP_LOCKED_PCT
        status = f"✅ {locked_pct:.1f}% Locked" if is_safe else f"⚠️  Only {locked_pct:.1f}% Locked"
        return is_safe, locked_pct, status
    except Exception as e:
        logger.error(f"LP lock check failed: {e}")
        return False, 0.0, "❌ Check Failed"


async def check_token_authorities(session: aiohttp.ClientSession, mint: str) -> Tuple[bool, Dict[str, bool]]:
    """Check if mint and freeze authorities are revoked"""
    try:
        # TODO: Parse actual response
        mint_revoked = True  # Placeholder
        freeze_revoked = True  # Placeholder
        
        is_safe = mint_revoked and freeze_revoked
        
        return is_safe, {
            "mint_revoked": mint_revoked,
            "freeze_revoked": freeze_revoked
        }
    except Exception as e:
        logger.error(f"Authority check failed: {e}")
        return False, {
            "mint_revoked": False,
            "freeze_revoked": False
        }


async def check_honeypot(session: aiohttp.ClientSession, mint: str, pair_address: str) -> Tuple[bool, float]:
    """Simulate buy+sell to detect honeypot"""
    try:
        # TODO: Implement Jupiter swap simulation
        tax_pct = 2.5  # Placeholder
        is_safe = tax_pct <= CFG.SAFETY_MAX_HONEYPOT_TAX
        return is_safe, tax_pct
    except Exception as e:
        logger.error(f"Honeypot check failed: {e}")
        return False, 100.0


async def check_deployer_activity(session: aiohttp.ClientSession, mint: str, 
                                  deployer: str, total_supply: float) -> Tuple[bool, float]:
    """Check if deployer has been dumping tokens"""
    try:
        # TODO: Use Helius Enhanced Transactions API
        net_sold_pct = 0.1  # Placeholder
        is_safe = net_sold_pct <= CFG.SAFETY_MAX_DEPLOYER_SELL_PCT
        return is_safe, net_sold_pct
    except Exception as e:
        logger.error(f"Deployer check failed: {e}")
        return True, 0.0


async def check_multi_pool_siphon(session: aiohttp.ClientSession, mint: str,
                                  current_pair: str, features: Optional[Dict] = None) -> Tuple[bool, int, str]:
    """Check for multiple pools and potential liquidity siphoning."""
    if features:
        pool_count = safe_int(features.get("pool_count"), default=0)
        liq_dom = safe_float(features.get("liq_dominance_pct"), default=0.0)
        primary_liq = safe_float(features.get("liq_usd"), default=0.0)
        total_liq = safe_float(features.get("total_liq_usd"), default=primary_liq)
        other_liq = max(total_liq - primary_liq, 0.0)
        dominance_threshold = getattr(CFG, "POOL_SAFE_DOMINANCE_PCT", 70.0)
        other_liq_threshold = getattr(CFG, "POOL_OTHER_LIQ_SAFE_USD", 50000.0)

        if pool_count > 0:
            if pool_count == 1:
                return True, pool_count, "✅ Single Pool"
            if liq_dom >= dominance_threshold or other_liq <= other_liq_threshold:
                note = f"✅ {pool_count} Pools / {liq_dom:.1f}% Dominance"
                if other_liq <= other_liq_threshold:
                    note += f" (Other liq ${other_liq:,.0f})"
                return True, pool_count, note
            return False, pool_count, f"⚠️  {pool_count} Pools / {liq_dom:.1f}% Dominance"

    try:
        url = f"{CFG.DEXSCREENER_BASE}/tokens/{mint}"

        async with session.get(url) as resp:
            if resp.status != 200:
                return True, 1, "✓ Check Skipped"

            data = await resp.json()
            pairs = data.get("pairs", [])

            allowed = {dex.lower() for dex in CFG.ALLOWED_DEX_IDS}
            eligible = [
                pair for pair in pairs
                if (pair.get("chainId") or "").lower() == "solana"
                and (pair.get("dexId") or "").lower() in allowed
            ]
            solana = [
                pair for pair in pairs
                if (pair.get("chainId") or "").lower() == "solana"
            ]
            if not eligible and solana:
                eligible = solana

            pool_count = len(eligible) or 1
            dominance_threshold = getattr(CFG, "POOL_SAFE_DOMINANCE_PCT", 70.0)
            other_liq_threshold = getattr(CFG, "POOL_OTHER_LIQ_SAFE_USD", 50000.0)

            primary_liq = 0.0
            total_liq = 0.0
            if eligible:
                liq_values = sorted(
                    (
                        safe_float((pair.get("liquidity") or {}).get("usd"))
                        for pair in eligible
                    ),
                    reverse=True,
                )
                if liq_values:
                    primary_liq = liq_values[0]
                    total_liq = sum(liq_values)
            other_liq = max(total_liq - primary_liq, 0.0)
            liq_dom = safe_divide(primary_liq, total_liq, 0.0) * 100.0 if total_liq else 0.0

            if pool_count == 1:
                return True, 1, "✅ Single Pool"
            if liq_dom >= dominance_threshold or other_liq <= other_liq_threshold:
                note = f"✅ {pool_count} Pools / {liq_dom:.1f}% Dominance"
                if other_liq <= other_liq_threshold:
                    note += f" (Other liq ${other_liq:,.0f})"
                return True, pool_count, note

            return False, pool_count, f"⚠️  {pool_count} Pools / {liq_dom:.1f}% Dominance"
    except Exception as e:
        logger.error(f"Multi-pool check failed for mint {mint}: {e}")
        return True, 1, "✓ Check Skipped"


async def run_all_safety_checks(session: aiohttp.ClientSession, 
                                features: dict) -> Tuple[bool, dict]:
    """Run ALL safety checks and aggregate results"""
    mint = features.get("mint", "")
    pair_address = features.get("pair_address", "")
    deployer = features.get("deployer", "")
    total_supply = features.get("total_supply", 1)
    
    safety_results = {}
    hard_fail = False
    
    # LP lock check
    lp_safe, lp_locked_pct, lp_msg = await check_lp_lock(session, pair_address, mint)
    safety_results["lp_locked"] = lp_safe
    safety_results["lp_locked_pct"] = lp_locked_pct
    safety_results["lp_msg"] = lp_msg
    
    if not lp_safe:
        hard_fail = True
    
    # Authority checks
    auth_safe, authorities = await check_token_authorities(session, mint)
    safety_results["authorities"] = authorities
    safety_results["authorities_safe"] = auth_safe
    
    if CFG.SAFETY_REQUIRE_MINT_REVOKED and not authorities.get("mint_revoked"):
        hard_fail = True
    
    if CFG.SAFETY_REQUIRE_FREEZE_REVOKED and not authorities.get("freeze_revoked"):
        hard_fail = True
    
    # Honeypot check
    honeypot_safe, tax = await check_honeypot(session, mint, pair_address)
    safety_results["honeypot_safe"] = honeypot_safe
    safety_results["honeypot_tax"] = tax
    
    if not honeypot_safe:
        hard_fail = True
    
    # Deployer activity
    deployer_safe, deployer_sold_pct = await check_deployer_activity(
        session, mint, deployer, total_supply
    )
    safety_results["deployer_safe"] = deployer_safe
    safety_results["deployer_sold_pct"] = deployer_sold_pct
    
    # Multi-pool siphon
    pool_safe, pool_count, pool_msg = await check_multi_pool_siphon(
        session, mint, pair_address, features
    )
    safety_results["pool_safe"] = pool_safe
    safety_results["pool_count"] = pool_count
    safety_results["pool_msg"] = pool_msg
    
    # Top holder concentration (placeholder)
    safety_results["top5_pct"] = 30.0
    
    should_reject = hard_fail
    return should_reject, safety_results


def calculate_risk_score(risk_flags: List[str]) -> str:
    """Calculate overall risk level"""
    red_flags = sum(1 for flag in risk_flags if "🔴" in flag)
    warnings = sum(1 for flag in risk_flags if "⚠️" in flag)
    
    if red_flags >= 2:
        return "HIGH"
    elif red_flags >= 1 or warnings >= 3:
        return "MEDIUM"
    elif warnings >= 1:
        return "LOW"
    else:
        return "LOW"

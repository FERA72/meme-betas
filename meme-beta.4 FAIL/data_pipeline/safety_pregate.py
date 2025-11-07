# data_pipeline/safety_pregate.py
"""
Safety Pre-Gate - Fast cheap checks BEFORE ML

These are simple checks to filter obvious rugs/noise.
If any check fails, we reject the token and log the reason.
This saves compute by not running ML on obvious trash.
"""

import logging
from typing import Dict, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SafetyCheckResult:
    """Result of safety pre-gate checks."""
    passed: bool  # Did token pass all checks?
    rejection_reason: Optional[str] = None  # Why was it rejected (if failed)
    warnings: list = None  # List of warnings (non-fatal issues)
    
    # Individual check results
    mint_authority_ok: bool = False
    freeze_authority_ok: bool = False
    liquidity_ok: bool = False
    top_holder_ok: bool = False
    decimals_ok: bool = False
    
    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


class SafetyPreGate:
    """
    Runs minimal safety checks before passing to ML model.
    
    Fast checks to catch obvious rugs:
    - mint_authority_revoked?
    - freeze_authority_disabled?
    - usd_liquidity >= MIN_LIQ?
    - top_holder_pct <= MAX_TOP_HOLDER?
    - decimals sensible (6-9)?
    """
    
    def __init__(
        self,
        min_liq_usd: float = 3000.0,  # REPLACE_ME - Minimum $3k liquidity
        max_top_holder_pct: float = 0.60,  # REPLACE_ME - Top holder max 60%
        require_mint_revoked: bool = True,  # REPLACE_ME
        require_freeze_disabled: bool = True,  # REPLACE_ME
        min_decimals: int = 6,  # REPLACE_ME
        max_decimals: int = 9  # REPLACE_ME
    ):
        self.min_liq_usd = min_liq_usd
        self.max_top_holder_pct = max_top_holder_pct
        self.require_mint_revoked = require_mint_revoked
        self.require_freeze_disabled = require_freeze_disabled
        self.min_decimals = min_decimals
        self.max_decimals = max_decimals
        
        # Stats
        self.total_checked = 0
        self.total_passed = 0
        self.total_rejected = 0
        self.rejection_reasons: Dict[str, int] = {}
        
        logger.info(f"🚦 Safety pre-gate: min_liq=${min_liq_usd:,.0f}, max_top={max_top_holder_pct*100:.0f}%")
    
    async def check_token(
        self,
        token_data: Dict,
        pool_data: Dict,
        holder_data: Optional[Dict] = None
    ) -> SafetyCheckResult:
        """
        Run all safety checks on a token.
        
        Args:
            token_data: {mint, decimals, mint_authority, freeze_authority}
            pool_data: {liquidity_usd, pair_address}
            holder_data: {top_holders: [{address, pct}]}
        
        Returns:
            SafetyCheckResult with pass/fail
        """
        self.total_checked += 1
        result = SafetyCheckResult(passed=True)
        
        # Check 1: Mint authority
        mint_auth_passed, mint_auth_msg = self._check_mint_authority(token_data)
        result.mint_authority_ok = mint_auth_passed
        if not mint_auth_passed and self.require_mint_revoked:
            result.passed = False
            result.rejection_reason = mint_auth_msg
            return self._finalize_result(result)
        
        # Check 2: Freeze authority
        freeze_passed, freeze_msg = self._check_freeze_authority(token_data)
        result.freeze_authority_ok = freeze_passed
        if not freeze_passed and self.require_freeze_disabled:
            result.passed = False
            result.rejection_reason = freeze_msg
            return self._finalize_result(result)
        
        # Check 3: Liquidity
        liq_passed, liq_msg = self._check_liquidity(pool_data)
        result.liquidity_ok = liq_passed
        if not liq_passed:
            result.passed = False
            result.rejection_reason = liq_msg
            return self._finalize_result(result)
        
        # Check 4: Top holder
        if holder_data:
            holder_passed, holder_msg = self._check_top_holder(holder_data)
            result.top_holder_ok = holder_passed
            if not holder_passed:
                result.passed = False
                result.rejection_reason = holder_msg
                return self._finalize_result(result)
        else:
            result.top_holder_ok = True  # Assume OK if no data
        
        # Check 5: Decimals
        decimals_passed, decimals_msg = self._check_decimals(token_data)
        result.decimals_ok = decimals_passed
        if not decimals_passed:
            result.passed = False
            result.rejection_reason = decimals_msg
            return self._finalize_result(result)
        
        return self._finalize_result(result)
    
    def _check_mint_authority(self, token_data: Dict) -> Tuple[bool, str]:
        """Check if mint authority is revoked (can't mint infinite tokens)."""
        mint_authority = token_data.get('mint_authority')
        if mint_authority is None or mint_authority == 'null' or mint_authority == '':
            return True, "Mint revoked ✅"
        return False, "Mint NOT revoked (can mint infinite)"
    
    def _check_freeze_authority(self, token_data: Dict) -> Tuple[bool, str]:
        """Check if freeze authority is disabled (can't freeze your tokens)."""
        freeze_authority = token_data.get('freeze_authority')
        if freeze_authority is None or freeze_authority == 'null' or freeze_authority == '':
            return True, "Freeze disabled ✅"
        return False, "Freeze active (honeypot risk)"
    
    def _check_liquidity(self, pool_data: Dict) -> Tuple[bool, str]:
        """Check if liquidity meets minimum."""
        liquidity_usd = pool_data.get('liquidity_usd', 0.0)
        if liquidity_usd >= self.min_liq_usd:
            return True, f"Liq OK: ${liquidity_usd:,.0f} ✅"
        return False, f"Liq too low: ${liquidity_usd:,.0f} < ${self.min_liq_usd:,.0f}"
    
    def _check_top_holder(self, holder_data: Dict) -> Tuple[bool, str]:
        """Check if top holder owns too much."""
        top_holders = holder_data.get('top_holders', [])
        if not top_holders:
            return True, "No holder data"
        
        top_holder_pct = top_holders[0].get('pct', 0.0)
        if top_holder_pct <= self.max_top_holder_pct:
            return True, f"Top holder OK: {top_holder_pct*100:.1f}% ✅"
        return False, f"Top holder owns {top_holder_pct*100:.1f}% > {self.max_top_holder_pct*100:.0f}%"
    
    def _check_decimals(self, token_data: Dict) -> Tuple[bool, str]:
        """Check if decimals are sensible (6-9 for normal tokens)."""
        decimals = token_data.get('decimals')
        if decimals is None:
            return False, "Decimals not available"
        if self.min_decimals <= decimals <= self.max_decimals:
            return True, f"Decimals OK: {decimals} ✅"
        return False, f"Decimals out of range: {decimals}"
    
    def _finalize_result(self, result: SafetyCheckResult) -> SafetyCheckResult:
        """Update stats and log result."""
        if result.passed:
            self.total_passed += 1
            logger.info(f"✅ Safety pre-gate PASSED")
        else:
            self.total_rejected += 1
            logger.info(f"❌ Safety pre-gate REJECTED: {result.rejection_reason}")
            self.rejection_reasons[result.rejection_reason] = \
                self.rejection_reasons.get(result.rejection_reason, 0) + 1
        
        return result
    
    def get_stats(self) -> Dict:
        """Get statistics."""
        pass_rate = self.total_passed / max(self.total_checked, 1)
        return {
            'total_checked': self.total_checked,
            'total_passed': self.total_passed,
            'total_rejected': self.total_rejected,
            'pass_rate': pass_rate,
            'rejection_reasons': self.rejection_reasons
        }

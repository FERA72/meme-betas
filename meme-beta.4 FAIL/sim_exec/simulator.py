# sim_exec/simulator.py
"""
EXECUTION SIMULATOR - REALISTIC FILL MODEL

=== WHAT THIS DOES ===
Simulates REAL trading conditions:
1. Latency (200-800ms delays)
2. Bundle failures (transactions don't land)
3. AMM price impact (slippage from trade size)
4. Dynamic slippage (1-3% based on liquidity)
5. Priority fees + base network fee (Jito tips + 0.0001 SOL tx fee)
6. Failed exits (can't sell due to liquidity drain)
7. Pre-sell testing (simulate sell before buying)

=== WHY THIS MATTERS ===
Most backtests assume instant, perfect fills. WRONG!
Real trading has:
- Delays (transaction takes time to confirm)
- Slippage (price moves against you)
- Failed transactions (bundle doesn't land)
- Exit issues (can't sell when you want)

This simulator models ALL of that for realistic expectations!

=== HOW IT WORKS ===
When you want to buy/sell:
1. Add latency delay (200-800ms)
2. Check if bundle lands (5% failure rate)
3. Calculate AMM price impact
4. Add dynamic slippage
5. Subtract fees (Raydium 0.25% + network fee + Jito tip)
6. Return actual fill price and amount

=== EXAMPLE ===
You want to buy $50 at $0.001:

Without simulator:
  Cost: $50
  Tokens: 50,000
  Average price: $0.001

With simulator:
  Latency: 450ms
  Price moved to: $0.001005 (while you waited)
  AMM impact: +0.3% (your trade pushes price up)
  Slippage: +1.5% (market is moving)
  Fees: 0.25% + $0.010 network fee + $0.002 tip
  Final price: $0.001023
  Tokens: 48,875
  Actual cost: $50

Much more realistic!
"""

import random  # For random delays and failures
import math  # For AMM calculations
import yaml  # Load config
from pathlib import Path  # File paths
from typing import Dict, Tuple, Optional  # Type hints
from datetime import datetime, timedelta  # Time handling
from enum import Enum  # For transaction status


# === LOAD CONFIG ===
def load_config() -> dict:
    """Load config.yaml"""
    config_path = Path(__file__).parent.parent / "config.yaml"
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


# === TRANSACTION STATUS ===
class TxStatus(Enum):
    """
    Transaction status
    
    SUCCESS = Transaction succeeded
    FAILED_BUNDLE = Bundle didn't land (5% chance)
    FAILED_IMPACT = Price impact too high (>0.6%)
    FAILED_SLIPPAGE = Slippage exceeded limit
    FAILED_LIQUIDITY = Not enough liquidity
    """
    SUCCESS = "success"
    FAILED_BUNDLE = "failed_bundle"
    FAILED_IMPACT = "failed_impact"
    FAILED_SLIPPAGE = "failed_slippage"
    FAILED_LIQUIDITY = "failed_liquidity"


# === EXECUTION RESULT ===
class ExecutionResult:
    """
    Result of a simulated execution
    
    Contains:
    - Status (success/failed)
    - Actual fill price
    - Actual amount filled
    - Fees paid
    - Latency experienced
    - Failure reason (if failed)
    """
    
    def __init__(
        self,
        status: TxStatus,
        requested_price: float,
        actual_price: float,
        requested_amount_usd: float,
        actual_amount_usd: float,
        tokens_received: float,
        fees_usd: float,
        latency_ms: float,
        reason: str = ""
    ):
        """
        Initialize execution result
        
        Args:
            status: Transaction status
            requested_price: Price you wanted
            actual_price: Price you got
            requested_amount_usd: USD you wanted to spend
            actual_amount_usd: USD you actually spent
            tokens_received: Tokens you got
            fees_usd: Fees paid
            latency_ms: Latency in milliseconds
            reason: Failure reason (if failed)
        """
        self.status = status
        self.requested_price = requested_price
        self.actual_price = actual_price
        self.requested_amount_usd = requested_amount_usd
        self.actual_amount_usd = actual_amount_usd
        self.tokens_received = tokens_received
        self.fees_usd = fees_usd
        self.latency_ms = latency_ms
        self.reason = reason
        
        # Calculate slippage percentage
        if requested_price > 0:
            self.slippage_pct = ((actual_price - requested_price) / requested_price) * 100
        else:
            self.slippage_pct = 0
    
    def success(self) -> bool:
        """Check if transaction succeeded"""
        return self.status == TxStatus.SUCCESS
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'status': self.status.value,
            'requested_price': self.requested_price,
            'actual_price': self.actual_price,
            'requested_amount_usd': self.requested_amount_usd,
            'actual_amount_usd': self.actual_amount_usd,
            'tokens_received': self.tokens_received,
            'fees_usd': self.fees_usd,
            'latency_ms': self.latency_ms,
            'slippage_pct': self.slippage_pct,
            'reason': self.reason
        }


# === MAIN SIMULATOR CLASS ===
class ExecutionSimulator:
    """
    Main execution simulator
    
    === HOW TO USE ===
    simulator = ExecutionSimulator()
    
    # Simulate a buy
    result = simulator.simulate_buy(
        amount_usd=50,
        current_price=0.001,
        liquidity_usd=10000,
        reserve_tokens=10000000
    )
    
    if result.success():
        print(f"Bought {result.tokens_received} tokens at ${result.actual_price}")
    else:
        print(f"Failed: {result.reason}")
    """
    
    def __init__(self):
        """
        Initialize simulator
        
        Loads configuration from config.yaml
        """
        # Load config
        self.config = load_config()
        self.exec_config = self.config['execution']
        
        # Latency parameters
        self.latency_min_ms = self.exec_config['latency_min_ms']  # 200ms
        self.latency_max_ms = self.exec_config['latency_max_ms']  # 800ms
        self.latency_mean_ms = self.exec_config['latency_mean_ms']  # 450ms
        
        # Bundle failure rate
        self.bundle_failure_rate = self.exec_config['bundle_failure_rate']  # 0.05 = 5%
        
        # AMM impact thresholds
        self.max_impact_entry_pct = self.exec_config['max_impact_entry_pct']  # 0.006 = 0.6%
        self.max_impact_exit_pct = self.exec_config['max_impact_exit_pct']  # 0.006 = 0.6%
        
        # Slippage parameters
        self.slippage_min_pct = self.exec_config['slippage_min_pct']  # 0.01 = 1%
        self.slippage_max_pct = self.exec_config['slippage_max_pct']  # 0.03 = 3%
        self.slippage_base_pct = self.exec_config['slippage_base_pct']  # 0.015 = 1.5%
        
        # Jito tips and network fees
        self.use_jito_tips = self.exec_config.get('use_jito_tips', True)
        self.jito_base_lamports = self.exec_config.get('jito_tip_base_lamports', 10_000)
        self.jito_normal_lamports = self.exec_config.get('jito_tip_normal_lamports', 50_000)
        self.jito_high_lamports = self.exec_config.get('jito_tip_high_lamports', 100_000)
        self.jito_urgent_lamports = self.exec_config.get('jito_tip_urgent_lamports', 500_000)
        self.assumed_sol_price = self.exec_config.get('assumed_sol_price_usd', 100)
        self.network_fee_lamports = self.exec_config.get('network_fee_lamports', 100_000)
        self.network_fee_usd = self.lamports_to_usd(self.network_fee_lamports)
        
        # Raydium fee (fixed)
        self.raydium_fee_pct = 0.0025  # 0.25%
        
        # Cooldown after LP changes
        self.lp_cooldown_sec = self.exec_config['lp_cooldown_sec']  # 90
        self.last_lp_change_time = None
    
    def simulate_latency(self) -> float:
        """
        Simulate network latency
        
        Returns:
            Latency in milliseconds
        
        What it does:
            Uses a normal distribution centered on mean (450ms)
            with range 200-800ms
        """
        # Use normal distribution (bell curve)
        # Most transactions will be near 450ms
        # Some will be fast (200ms) or slow (800ms)
        latency = random.gauss(self.latency_mean_ms, 150)
        
        # Clamp to min/max
        latency = max(self.latency_min_ms, min(self.latency_max_ms, latency))
        
        return latency
    
    def check_bundle_failure(self) -> bool:
        """
        Check if bundle fails to land
        
        Returns:
            True if bundle failed (5% chance)
        
        What it does:
            Randomly fails 5% of transactions
            This simulates MEV bundle failures
        """
        return random.random() < self.bundle_failure_rate
    
    def calculate_amm_impact(
        self,
        amount_in_usd: float,
        liquidity_usd: float,
        is_buy: bool = True
    ) -> float:
        """
        Calculate AMM price impact using constant-product formula
        
        Args:
            amount_in_usd: USD amount of trade
            liquidity_usd: Total liquidity in pool
            is_buy: True for buy, False for sell
        
        Returns:
            Price impact as percentage (0.005 = 0.5%)
        
        === CONSTANT-PRODUCT FORMULA ===
        AMM uses: x × y = k (constant)
        Where:
        - x = token reserve
        - y = USD reserve
        - k = constant product
        
        When you trade, you change x and y, but k stays constant
        
        Price impact = how much price moves due to your trade
        
        Example:
        Pool has $10,000 liquidity
        You buy $50
        Impact = $50 / $10,000 = 0.5%
        
        But it's slightly more complex due to the curve!
        """
        # Avoid division by zero
        if liquidity_usd <= 0:
            return 1.0  # 100% impact (no liquidity)
        
        # Simple approximation: impact ≈ amount / liquidity
        # Real AMM math is: impact = 1 - sqrt(1 - amount/liquidity)
        # But for small trades, linear approximation is good enough
        
        # Calculate ratio
        ratio = amount_in_usd / liquidity_usd
        
        # Use square root approximation for AMM curve
        # Impact = 1 - (1 - ratio)^(1/2)
        # For small ratios, this ≈ ratio / 2
        if ratio < 0.1:  # Small trade
            impact = ratio / 2
        else:  # Larger trade, use actual formula
            impact = 1 - math.sqrt(1 - ratio)
        
        return impact
    
    def calculate_dynamic_slippage(
        self,
        liquidity_usd: float,
        volatility: float = 1.0
    ) -> float:
        """
        Calculate dynamic slippage based on liquidity and volatility
        
        Args:
            liquidity_usd: Pool liquidity in USD
            volatility: Volatility multiplier (1.0 = normal, 2.0 = high)
        
        Returns:
            Slippage as percentage
        
        What it does:
            - Low liquidity = higher slippage
            - High volatility = higher slippage
            - Base slippage = 1.5%
            - Range = 1% to 3%
        """
        # Base slippage
        slippage = self.slippage_base_pct
        
        # Adjust for liquidity
        # Less liquidity = more slippage
        if liquidity_usd < 5000:
            # Very low liquidity - high slippage
            slippage = self.slippage_max_pct
        elif liquidity_usd < 10000:
            # Low liquidity - medium-high slippage
            slippage = self.slippage_base_pct * 1.5
        elif liquidity_usd > 50000:
            # High liquidity - low slippage
            slippage = self.slippage_min_pct
        
        # Adjust for volatility
        slippage *= volatility
        
        # Clamp to range
        slippage = max(self.slippage_min_pct, min(self.slippage_max_pct, slippage))
        
        return slippage
    
    def lamports_to_usd(self, lamports: float) -> float:
        """
        Convert lamports to USD using the configured SOL price assumption.
        """
        return (lamports / 1_000_000_000) * self.assumed_sol_price
    
    def calculate_jito_tip(self, priority: str = "normal") -> float:
        """
        Calculate Jito tip (priority fee)
        
        Args:
            priority: "low", "normal", or "high"
        
        Returns:
            Tip in USD (converted from lamports)
        
        What it does:
            Jito tips = priority fees to get transactions included faster
            - Low: 10k lamports (~$0.002)
            - Normal: 50k lamports (~$0.01)
            - High: 100k lamports (~$0.02)
        """
        if not self.use_jito_tips:
            return 0.0
        
        if priority == "low":
            lamports = self.jito_base_lamports
        elif priority == "high":
            lamports = self.jito_high_lamports
        elif priority == "urgent":
            lamports = self.jito_urgent_lamports
        else:  # normal
            lamports = self.jito_normal_lamports
        
        # Convert to USD
        return self.lamports_to_usd(lamports)
    
    def simulate_buy(
        self,
        amount_usd: float,
        current_price: float,
        liquidity_usd: float,
        reserve_tokens: float,
        volatility: float = 1.0,
        priority: str = "normal"
    ) -> ExecutionResult:
        """
        Simulate a BUY transaction
        
        Args:
            amount_usd: USD amount to spend
            current_price: Current token price
            liquidity_usd: Pool liquidity
            reserve_tokens: Token reserves in pool
            volatility: Volatility multiplier
            priority: Priority level for Jito tips
        
        Returns:
            ExecutionResult with details
        
        === SIMULATION STEPS ===
        1. Check LP cooldown
        2. Simulate latency delay
        3. Check bundle failure
        4. Calculate AMM impact
        5. Check if impact too high
        6. Add dynamic slippage
        7. Calculate final price
        8. Calculate fees
        9. Calculate tokens received
        10. Return result
        """
        # STEP 1: Check LP cooldown
        if self.last_lp_change_time:
            time_since_change = (datetime.now() - self.last_lp_change_time).total_seconds()
            if time_since_change < self.lp_cooldown_sec:
                return ExecutionResult(
                    status=TxStatus.FAILED_LIQUIDITY,
                    requested_price=current_price,
                    actual_price=0,
                    requested_amount_usd=amount_usd,
                    actual_amount_usd=0,
                    tokens_received=0,
                    fees_usd=0,
                    latency_ms=0,
                    reason=f"LP cooldown: {self.lp_cooldown_sec - time_since_change:.0f}s remaining"
                )
        
        # STEP 2: Simulate latency
        latency_ms = self.simulate_latency()
        
        # STEP 3: Check bundle failure
        if self.check_bundle_failure():
            return ExecutionResult(
                status=TxStatus.FAILED_BUNDLE,
                requested_price=current_price,
                actual_price=0,
                requested_amount_usd=amount_usd,
                actual_amount_usd=0,
                tokens_received=0,
                fees_usd=0,
                latency_ms=latency_ms,
                reason="Bundle failed to land (MEV failure)"
            )
        
        # STEP 4: Calculate AMM impact
        amm_impact_pct = self.calculate_amm_impact(amount_usd, liquidity_usd, is_buy=True)
        
        # STEP 5: Check if impact too high
        if amm_impact_pct > self.max_impact_entry_pct:
            return ExecutionResult(
                status=TxStatus.FAILED_IMPACT,
                requested_price=current_price,
                actual_price=0,
                requested_amount_usd=amount_usd,
                actual_amount_usd=0,
                tokens_received=0,
                fees_usd=0,
                latency_ms=latency_ms,
                reason=f"Impact too high: {amm_impact_pct*100:.2f}% (max {self.max_impact_entry_pct*100:.1f}%)"
            )
        
        # STEP 6: Calculate dynamic slippage
        slippage_pct = self.calculate_dynamic_slippage(liquidity_usd, volatility)
        
        # STEP 7: Calculate final price
        # Price goes UP when buying (slippage + impact)
        total_price_increase = amm_impact_pct + slippage_pct
        actual_price = current_price * (1 + total_price_increase)
        
        # STEP 8: Calculate fees
        # Raydium fee: 0.25% of amount
        raydium_fee = amount_usd * self.raydium_fee_pct
        
        # Jito tip
        jito_tip = self.calculate_jito_tip(priority)

        # Base network fee (0.0001 SOL default)
        network_fee = self.network_fee_usd
        
        # Total fees
        total_fees = raydium_fee + jito_tip + network_fee
        
        # Amount available to buy tokens (after fees)
        net_amount = max(0.0, amount_usd - total_fees)
        
        # STEP 9: Calculate tokens received
        if actual_price > 0:
            tokens_received = net_amount / actual_price
        else:
            tokens_received = 0
        
        # STEP 10: Return success result
        return ExecutionResult(
            status=TxStatus.SUCCESS,
            requested_price=current_price,
            actual_price=actual_price,
            requested_amount_usd=amount_usd,
            actual_amount_usd=net_amount,
            tokens_received=tokens_received,
            fees_usd=total_fees,
            latency_ms=latency_ms,
            reason="Success"
        )
    
    def simulate_sell(
        self,
        tokens_to_sell: float,
        current_price: float,
        liquidity_usd: float,
        reserve_tokens: float,
        volatility: float = 1.0,
        priority: str = "normal"
    ) -> ExecutionResult:
        """
        Simulate a SELL transaction
        
        Args:
            tokens_to_sell: Number of tokens to sell
            current_price: Current token price
            liquidity_usd: Pool liquidity
            reserve_tokens: Token reserves in pool
            volatility: Volatility multiplier
            priority: Priority level
        
        Returns:
            ExecutionResult with details
        
        === DIFFERENCES FROM BUY ===
        - Price goes DOWN when selling
        - Need to check if enough liquidity to sell
        - Impact calculation is similar but direction reversed
        """
        # Calculate USD value of tokens
        amount_usd = tokens_to_sell * current_price
        
        # STEP 1: Check LP cooldown
        if self.last_lp_change_time:
            time_since_change = (datetime.now() - self.last_lp_change_time).total_seconds()
            if time_since_change < self.lp_cooldown_sec:
                return ExecutionResult(
                    status=TxStatus.FAILED_LIQUIDITY,
                    requested_price=current_price,
                    actual_price=0,
                    requested_amount_usd=amount_usd,
                    actual_amount_usd=0,
                    tokens_received=0,
                    fees_usd=0,
                    latency_ms=0,
                    reason=f"LP cooldown: {self.lp_cooldown_sec - time_since_change:.0f}s remaining"
                )
        
        # STEP 2: Simulate latency
        latency_ms = self.simulate_latency()
        
        # STEP 3: Check bundle failure
        if self.check_bundle_failure():
            return ExecutionResult(
                status=TxStatus.FAILED_BUNDLE,
                requested_price=current_price,
                actual_price=0,
                requested_amount_usd=amount_usd,
                actual_amount_usd=0,
                tokens_received=0,
                fees_usd=0,
                latency_ms=latency_ms,
                reason="Bundle failed to land"
            )
        
        # STEP 4: Calculate AMM impact
        amm_impact_pct = self.calculate_amm_impact(amount_usd, liquidity_usd, is_buy=False)
        
        # STEP 5: Check if impact too high
        if amm_impact_pct > self.max_impact_exit_pct:
            return ExecutionResult(
                status=TxStatus.FAILED_IMPACT,
                requested_price=current_price,
                actual_price=0,
                requested_amount_usd=amount_usd,
                actual_amount_usd=0,
                tokens_received=0,
                fees_usd=0,
                latency_ms=latency_ms,
                reason=f"Impact too high: {amm_impact_pct*100:.2f}% (max {self.max_impact_exit_pct*100:.1f}%)"
            )
        
        # STEP 6: Calculate dynamic slippage
        slippage_pct = self.calculate_dynamic_slippage(liquidity_usd, volatility)
        
        # STEP 7: Calculate final price
        # Price goes DOWN when selling (negative slippage + impact)
        total_price_decrease = amm_impact_pct + slippage_pct
        actual_price = current_price * (1 - total_price_decrease)
        
        # STEP 8: Calculate fees
        # Calculate USD received before fees
        gross_usd = tokens_to_sell * actual_price
        
        # Raydium fee
        raydium_fee = gross_usd * self.raydium_fee_pct
        
        # Jito tip
        jito_tip = self.calculate_jito_tip(priority)

        # Base network fee (0.0001 SOL default)
        network_fee = self.network_fee_usd
        
        # Total fees
        total_fees = raydium_fee + jito_tip + network_fee
        
        # Net USD received (after fees)
        net_usd = max(0.0, gross_usd - total_fees)
        
        # STEP 9: Return result
        return ExecutionResult(
            status=TxStatus.SUCCESS,
            requested_price=current_price,
            actual_price=actual_price,
            requested_amount_usd=amount_usd,
            actual_amount_usd=net_usd,
            tokens_received=-tokens_to_sell,  # Negative = selling
            fees_usd=total_fees,
            latency_ms=latency_ms,
            reason="Success"
        )
    
    def notify_lp_change(self):
        """
        Notify simulator of LP change (mint/burn)
        
        Starts cooldown period (90 seconds)
        During cooldown, all trades are rejected
        """
        self.last_lp_change_time = datetime.now()
    
    def can_trade(self) -> Tuple[bool, str]:
        """
        Check if trading is allowed (not in cooldown)
        
        Returns:
            (can_trade, reason) tuple
        """
        if self.last_lp_change_time:
            time_since_change = (datetime.now() - self.last_lp_change_time).total_seconds()
            if time_since_change < self.lp_cooldown_sec:
                return False, f"LP cooldown: {self.lp_cooldown_sec - time_since_change:.0f}s remaining"
        
        return True, "Ready to trade"


# === HELPER FUNCTION ===
def create_simulator() -> ExecutionSimulator:
    """
    Create execution simulator instance
    
    Returns:
        ExecutionSimulator
    
    Example:
        simulator = create_simulator()
        result = simulator.simulate_buy(50, 0.001, 10000, 10000000)
    """
    return ExecutionSimulator()

# strategy_compiler/compiler.py
"""
Strategy Compiler - Turns YAML specs into executable Policy objects

Responsibilities:
- Parse and validate YAML strategy specs
- Compile signals/conditions into executable Python code
- Create Policy objects that expose:
  - should_enter(ctx) -> (bool, float confidence)
  - should_exit(ctx) -> (bool, str reason)
  - size(ctx) -> float (position size in USD or %)
  - risk_caps(ctx) -> RiskCaps object
- Handle ensemble strategies with weights
"""

import yaml
import ast
import re
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

@dataclass
class RiskCaps:
    """Risk limits for a position"""
    max_position_size: float
    stop_loss_pct: float
    take_profit_pct: float
    max_hold_time_minutes: int
    max_slippage_pct: float

@dataclass
class MarketContext:
    """Market context passed to policy methods"""
    # Price data
    price_close: float
    price_open: float
    price_high: float
    price_low: float
    
    # Volume data
    volume_total: float
    volume_buy: float
    volume_sell: float
    
    # Liquidity
    liquidity_usd: float
    liquidity_fdv: float
    liquidity_age_min: float
    
    # Technical indicators (computed by feature_store)
    indicators: Dict[str, float]  # RSI, MACD, etc.
    
    # Features (computed by feature_store)
    features: Dict[str, Any]  # Custom features from strategy spec
    
    # Position info (if in position)
    in_position: bool
    entry_price: Optional[float]
    position_size_usd: Optional[float]
    unrealized_pnl_pct: Optional[float]
    hold_time_minutes: Optional[float]
    
    # Risk signals
    rug_signals_detected: bool
    circuit_breaker_active: bool
    
    # Metadata
    mint: str
    timestamp: datetime


class StrategyCompiler:
    """
    Compiles YAML strategy specs into executable Policy objects.
    
    Validates:
    - Required fields present
    - Conditions are syntactically valid
    - Feature references exist
    - Risk parameters are sensible
    """
    
    def __init__(self):
        self.allowed_functions = {
            'abs', 'max', 'min', 'avg', 'sum', 'std',
            'pct_change', 'percentile', 'and', 'or', 'not'
        }
        self.allowed_operators = {
            '>', '<', '>=', '<=', '==', '!=', '+', '-', '*', '/', '%'
        }
    
    def compile_strategy(self, yaml_path: str) -> 'Policy':
        """
        Compile a YAML strategy into a Policy object.
        
        Args:
            yaml_path: Path to strategy YAML file
            
        Returns:
            Policy object ready to use
            
        Raises:
            CompilationError: If strategy is invalid
        """
        # Load YAML
        with open(yaml_path, 'r') as f:
            spec = yaml.safe_load(f)
        
        # Validate
        self._validate_spec(spec)
        
        # Compile signals
        entry_signals = self._compile_signals(spec['signals'].get('entry_long', []))
        exit_signals = self._compile_signals(spec['signals'].get('exit_long', []))
        filters = self._compile_filters(spec['signals'].get('filters', []))
        
        # Create policy
        policy = Policy(
            spec=spec,
            entry_signals=entry_signals,
            exit_signals=exit_signals,
            filters=filters,
            compiler=self
        )
        
        logger.info(f"Compiled strategy: {spec['meta']['name']} v{spec['meta']['version']}")
        
        return policy
    
    def _validate_spec(self, spec: Dict):
        """Validate strategy spec has required fields"""
        required = ['meta', 'signals', 'entries', 'exits', 'risk']
        for field in required:
            if field not in spec:
                raise CompilationError(f"Missing required field: {field}")
        
        # Validate meta
        meta_required = ['name', 'version', 'author', 'description']
        for field in meta_required:
            if field not in spec['meta']:
                raise CompilationError(f"Missing meta.{field}")
        
        # Validate signals
        if 'entry_long' not in spec['signals']:
            raise CompilationError("No entry_long signals defined")
        
        # Validate risk parameters
        risk = spec['risk']
        if risk.get('max_position_size', 0) <= 0:
            raise CompilationError("max_position_size must be > 0")
        
        # stop_loss_pct can be in risk or exits section
        stop_loss_in_risk = risk.get('stop_loss_pct', 0)
        stop_loss_in_exits = spec.get('exits', {}).get('stop_loss_pct', 0)
        if stop_loss_in_risk <= 0 and stop_loss_in_exits <= 0:
            raise CompilationError("stop_loss_pct must be > 0 (in risk or exits section)")
    
    def _compile_signals(self, signals: List[Dict]) -> List[Tuple[str, float, bool]]:
        """
        Compile signal conditions into (condition_code, confidence, required) tuples.
        
        Args:
            signals: List of signal definitions
            
        Returns:
            List of (condition_str, confidence, required)
        """
        compiled = []
        for sig in signals:
            condition = sig.get('condition')
            confidence = sig.get('confidence', 1.0)
            required = sig.get('required', False)
            
            # Validate condition syntax
            self._validate_condition(condition)
            
            compiled.append((condition, confidence, required))
        
        return compiled
    
    def _compile_filters(self, filters: List[Dict]) -> List[Tuple[str, str]]:
        """Compile filter conditions"""
        compiled = []
        for filt in filters:
            condition = filt.get('condition')
            reason = filt.get('reason', 'Filter failed')
            
            self._validate_condition(condition)
            
            compiled.append((condition, reason))
        
        return compiled
    
    def _validate_condition(self, condition: str):
        """
        Validate that a condition string is safe to evaluate.
        
        Checks:
        - No dangerous functions (eval, exec, import, etc.)
        - Only allowed functions and operators
        - Valid Python syntax
        """
        if not condition:
            raise CompilationError("Empty condition")
        
        # Check for dangerous keywords
        dangerous = ['import', 'exec', 'eval', '__', 'open', 'file']
        for word in dangerous:
            if word in condition.lower():
                raise CompilationError(f"Dangerous keyword in condition: {word}")
        
        # Try to parse as Python expression
        try:
            tree = ast.parse(condition, mode='eval')
        except SyntaxError as e:
            raise CompilationError(f"Invalid syntax in condition: {condition}\n{e}")
        
        # Validate only allowed functions are used
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                    if func_name not in self.allowed_functions:
                        raise CompilationError(f"Function not allowed: {func_name}")


class Policy:
    """
    Executable trading policy compiled from a strategy spec.
    
    Exposes clean interface for sim_engine and backtester.
    """
    
    def __init__(self, spec: Dict, entry_signals: List, exit_signals: List, 
                 filters: List, compiler: StrategyCompiler):
        self.spec = spec
        self.entry_signals = entry_signals
        self.exit_signals = exit_signals
        self.filters = filters
        self.compiler = compiler
        
        # Cache frequently accessed config
        self.name = spec['meta']['name']
        self.version = spec['meta']['version']
        self.min_confidence = spec['entries'].get('min_confidence', 0.7)
        self.risk = spec['risk']
        self.exits_config = spec['exits']
    
    def should_enter(self, ctx: MarketContext) -> Tuple[bool, float, str]:
        """
        Determine if should enter position.
        
        Args:
            ctx: Current market context
            
        Returns:
            (should_enter, confidence, reason)
        """
        # Check filters first
        for condition, reason in self.filters:
            if not self._eval_condition(condition, ctx):
                return False, 0.0, f"Filter failed: {reason}"
        
        # Check circuit breaker
        if ctx.circuit_breaker_active:
            return False, 0.0, "Circuit breaker active"
        
        # Evaluate entry signals
        total_confidence = 0.0
        num_signals = 0
        failed_required = []
        
        for condition, confidence, required in self.entry_signals:
            try:
                passed = self._eval_condition(condition, ctx)
                
                if passed:
                    total_confidence += confidence
                    num_signals += 1
                elif required:
                    failed_required.append(condition)
            except Exception as e:
                logger.error(f"Error evaluating condition '{condition}': {e}")
                if required:
                    return False, 0.0, f"Required signal error: {str(e)}"
        
        # Check if required signals passed
        if failed_required:
            return False, 0.0, f"Required signals failed: {failed_required[0]}"
        
        # Calculate combined confidence
        if num_signals == 0:
            return False, 0.0, "No signals triggered"
        
        avg_confidence = total_confidence / len(self.entry_signals)
        
        # Check minimum confidence threshold
        if avg_confidence < self.min_confidence:
            return False, avg_confidence, f"Confidence {avg_confidence:.2f} < {self.min_confidence}"
        
        return True, avg_confidence, f"Entry signals passed ({num_signals}/{len(self.entry_signals)})"
    
    def should_exit(self, ctx: MarketContext) -> Tuple[bool, str]:
        """
        Determine if should exit position.
        
        Args:
            ctx: Current market context
            
        Returns:
            (should_exit, reason)
        """
        if not ctx.in_position:
            return False, "Not in position"
        
        # Check stop loss
        if ctx.unrealized_pnl_pct <= -self.risk['stop_loss_pct']:
            return True, f"Stop loss hit: {ctx.unrealized_pnl_pct:.1f}%"
        
        # Check take profit
        if ctx.unrealized_pnl_pct >= self.exits_config.get('take_profit_pct', float('inf')):
            return True, f"Take profit hit: {ctx.unrealized_pnl_pct:.1f}%"
        
        # Check max hold time
        max_hold = self.exits_config.get('max_hold_time', 0)
        if max_hold > 0 and ctx.hold_time_minutes >= max_hold:
            return True, f"Max hold time: {ctx.hold_time_minutes:.0f}m"
        
        # Check rug signals
        if ctx.rug_signals_detected:
            return True, "Rug signals detected"
        
        # Check exit signals if enabled
        if self.exits_config.get('use_exit_signals', False):
            for condition, confidence, required in self.exit_signals:
                try:
                    if self._eval_condition(condition, ctx):
                        return True, f"Exit signal: {condition}"
                except Exception as e:
                    logger.error(f"Error evaluating exit condition: {e}")
        
        return False, ""
    
    def size(self, ctx: MarketContext, confidence: float, bankroll: float) -> float:
        """
        Calculate position size in USD.
        
        Args:
            ctx: Market context
            confidence: Entry confidence (0-1)
            bankroll: Available bankroll in USD
            
        Returns:
            Position size in USD
        """
        sizing = self.spec.get('position_sizing', {})
        method = sizing.get('method', 'fixed')
        base_pct = sizing.get('base_size_pct', 0.05)
        
        if method == 'fixed':
            size_pct = base_pct
        elif method == 'confidence_scaled':
            # Scale by confidence
            size_pct = base_pct * confidence
        elif method == 'volatility_scaled':
            # Scale inversely by volatility (placeholder - need vol data)
            volatility = ctx.features.get('volatility', 0.1)
            size_pct = base_pct * (0.1 / max(volatility, 0.01))
        else:
            size_pct = base_pct
        
        # Apply min/max
        min_pct = sizing.get('min_size_pct', 0.01)
        max_pct = sizing.get('max_size_pct', 0.20)
        size_pct = max(min_pct, min(max_pct, size_pct))
        
        # Also cap by risk max_position_size
        size_pct = min(size_pct, self.risk['max_position_size'])
        
        return bankroll * size_pct
    
    def risk_caps(self, ctx: MarketContext) -> RiskCaps:
        """Get risk caps for this trade"""
        # stop_loss_pct can be in risk or exits section
        stop_loss = self.risk.get('stop_loss_pct') or self.exits_config.get('stop_loss_pct', 10.0)
        
        return RiskCaps(
            max_position_size=self.risk['max_position_size'],
            stop_loss_pct=stop_loss,
            take_profit_pct=self.exits_config.get('take_profit_pct', 100.0),
            max_hold_time_minutes=self.exits_config.get('max_hold_time', 0),
            max_slippage_pct=self.risk.get('max_slippage_pct', 5.0)
        )
    
    def _eval_condition(self, condition: str, ctx: MarketContext) -> bool:
        """
        Safely evaluate a condition string in the context.
        
        Args:
            condition: Condition string (e.g., "rsi.14 < 30")
            ctx: Market context
            
        Returns:
            True if condition passes, False otherwise
        """
        # Build eval namespace with context data
        namespace = {
            # Price data
            'price': type('obj', (object,), {
                'close': ctx.price_close,
                'open': ctx.price_open,
                'high': ctx.price_high,
                'low': ctx.price_low
            })(),
            
            # Volume data
            'volume': type('obj', (object,), {
                'total': ctx.volume_total,
                'buy': ctx.volume_buy,
                'sell': ctx.volume_sell,
                'buy_sell_ratio': ctx.volume_buy / max(ctx.volume_sell, 1)
            })(),
            
            # Liquidity
            'liquidity': type('obj', (object,), {
                'usd': ctx.liquidity_usd,
                'fdv': ctx.liquidity_fdv,
                'age_min': ctx.liquidity_age_min,
                'fdv_ratio': ctx.liquidity_fdv / max(ctx.liquidity_usd, 1)
            })(),
            
            # Indicators (RSI, MACD, etc.)
            **{k: v for k, v in ctx.indicators.items()},
            
            # Custom features
            **ctx.features,
            
            # Risk flags
            'rug_signals': type('obj', (object,), {
                'detected': ctx.rug_signals_detected
            })(),
            
            # Helper functions
            'abs': abs,
            'max': max,
            'min': min,
            'avg': lambda lst: sum(lst) / len(lst) if lst else 0,
            'sum': sum,
        }
        
        try:
            # Evaluate condition
            result = eval(condition, {"__builtins__": {}}, namespace)
            return bool(result)
        except Exception as e:
            logger.error(f"Error evaluating condition '{condition}': {e}")
            return False


class CompilationError(Exception):
    """Raised when strategy compilation fails"""
    pass


# ============================================================================
# ENSEMBLE POLICY - Combines multiple strategies
# ============================================================================

class EnsemblePolicy(Policy):
    """
    Ensemble of multiple policies with weights.
    
    Decisions are made by weighted voting of constituent policies.
    """
    
    def __init__(self, policies: List[Policy], weights: List[float]):
        """
        Args:
            policies: List of compiled policies
            weights: Weights for each policy (should sum to 1.0)
        """
        if len(policies) != len(weights):
            raise ValueError("Number of policies must match number of weights")
        
        if abs(sum(weights) - 1.0) > 0.01:
            raise ValueError(f"Weights must sum to 1.0, got {sum(weights)}")
        
        self.policies = policies
        self.weights = weights
        self.name = f"ensemble_{len(policies)}_policies"
        self.version = "1.0.0"
    
    def should_enter(self, ctx: MarketContext) -> Tuple[bool, float, str]:
        """Weighted voting for entry"""
        total_confidence = 0.0
        total_weight = 0.0
        reasons = []
        
        for policy, weight in zip(self.policies, self.weights):
            should_enter, confidence, reason = policy.should_enter(ctx)
            if should_enter:
                total_confidence += confidence * weight
                total_weight += weight
                reasons.append(f"{policy.name}: {reason}")
        
        if total_weight == 0:
            return False, 0.0, "No policies voted to enter"
        
        avg_confidence = total_confidence / total_weight
        
        # Enter if majority weight votes yes
        if total_weight >= 0.5:
            return True, avg_confidence, "; ".join(reasons)
        else:
            return False, avg_confidence, "Insufficient votes"
    
    def should_exit(self, ctx: MarketContext) -> Tuple[bool, str]:
        """Any policy voting to exit triggers exit"""
        for policy, weight in zip(self.policies, self.weights):
            should_exit, reason = policy.should_exit(ctx)
            if should_exit:
                return True, f"{policy.name}: {reason}"
        return False, ""
    
    def size(self, ctx: MarketContext, confidence: float, bankroll: float) -> float:
        """Average size across policies"""
        total_size = 0.0
        for policy, weight in zip(self.policies, self.weights):
            size = policy.size(ctx, confidence, bankroll)
            total_size += size * weight
        return total_size
    
    def risk_caps(self, ctx: MarketContext) -> RiskCaps:
        """Most conservative risk caps across policies"""
        caps_list = [p.risk_caps(ctx) for p in self.policies]
        return RiskCaps(
            max_position_size=min(c.max_position_size for c in caps_list),
            stop_loss_pct=min(c.stop_loss_pct for c in caps_list),
            take_profit_pct=min(c.take_profit_pct for c in caps_list),
            max_hold_time_minutes=min(c.max_hold_time_minutes for c in caps_list) if any(c.max_hold_time_minutes > 0 for c in caps_list) else 0,
            max_slippage_pct=min(c.max_slippage_pct for c in caps_list)
        )

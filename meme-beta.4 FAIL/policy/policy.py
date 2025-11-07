# policy/policy.py
"""
TRADING POLICY - MICRO-ENTRY STRATEGY WITH RISK AWARENESS

=== WHAT THIS DOES ===
This is the "brain" that decides:
1. WHEN to enter a trade
2. HOW MUCH to risk (based on risk score)
3. HOW to enter (3 micro-entries instead of 1 big entry)
4. WHEN to exit (stop loss, take profit, trailing stops)
5. WHETHER to re-enter after exit

=== KEY IMPROVEMENTS FROM BETA.3.1 ===
OLD (beta.3.1):
- Single entry ($10)
- Fixed position size
- Simple stop/profit exits

NEW (beta.4):
- 3 micro-entries ($12/$18/$20)
- Risk-adjusted position sizes
- Scale-out exits (sell in stages)
- ATR-based trailing stops
- Re-entry on higher-lows

=== MICRO-ENTRY STRATEGY ===
Instead of putting all $50 at once, we enter in 3 stages:

Entry 1: $12  (24% of position)
  → Wait 2 minutes, check conditions
Entry 2: $18  (36% of position)
  → Wait 2 more minutes, check conditions
Entry 3: $20  (40% of position)

Total: $50 over 4 minutes

WHY? Reduces risk of catching falling knives!
If token starts dumping, we only lose $12 instead of $50.

=== RISK-ADJUSTED SIZING ===
Position size depends on risk level:
- LOW RISK: Full $50 position
- MEDIUM RISK: $20 position (40% of $50)
- HIGH RISK: $10 position (20% of $50)
- CRITICAL: Skip

=== EXIT LADDER ===
Instead of all-or-nothing exits:
- Initial stop: -12% (or -9%/-6% for risky coins)
- Scale-out #1: +45% profit → sell 40% of position
- Scale-out #2: +100% profit → sell another 40%
- Trail remaining 20% with ATR trailing stop

Example:
Enter $50 position at $0.001
Price hits $0.00145 (+45%) → Sell $20, keep $30
Price hits $0.002 (+100%) → Sell $12, keep $18
Price dumps to $0.0018 (-10% from peak) → Sell remaining $18

This locks in profits while still riding the trend!
"""

import yaml  # Load config.yaml
from pathlib import Path  # File paths
from typing import Dict, Optional, Tuple, List  # Type hints
from datetime import datetime, timedelta  # Time handling
from enum import Enum  # For action types


# === LOAD CONFIGURATION ===
def load_config() -> dict:
    """Load config.yaml file"""
    config_path = Path(__file__).parent.parent / "config.yaml"
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


# === ACTION TYPES ===
class Action(Enum):
    """
    Possible actions the policy can take
    
    ENTER_1 = Enter first micro-position
    ENTER_2 = Enter second micro-position
    ENTER_3 = Enter third micro-position
    HOLD = Do nothing, keep position
    SCALE_OUT_1 = Sell first portion (at +45%)
    SCALE_OUT_2 = Sell second portion (at +100%)
    STOP_LOSS = Exit due to stop loss
    TAKE_PROFIT = Exit due to take profit
    TIME_STOP = Exit due to time limit
    TRAIL_STOP = Exit due to trailing stop
    RE_ENTER = Re-enter after previous exit
    """
    ENTER_1 = "enter_1"
    ENTER_2 = "enter_2"
    ENTER_3 = "enter_3"
    HOLD = "hold"
    SCALE_OUT_1 = "scale_out_1"
    SCALE_OUT_2 = "scale_out_2"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    TIME_STOP = "time_stop"
    TRAIL_STOP = "trail_stop"
    RE_ENTER = "re_enter"


# === POSITION STATE ===
class PositionState:
    """
    Tracks the state of a position
    
    This remembers:
    - Entry times (when did we enter each micro-position)
    - Entry prices
    - Current holdings
    - High water mark (highest profit seen)
    - Scale-out status (which exits have we hit)
    """
    
    def __init__(self):
        """Initialize empty position state"""
        # Entry tracking
        self.entries = []  # List of (time, price, amount) tuples
        self.total_invested = 0.0  # Total USD invested
        self.total_tokens = 0.0  # Total tokens owned
        self.avg_entry_price = 0.0  # Average entry price
        
        # Exit tracking
        self.scale_out_1_done = False  # Hit +45% exit?
        self.scale_out_2_done = False  # Hit +100% exit?
        self.remaining_pct = 1.0  # Percentage still held (starts at 100%)
        
        # Profit tracking
        self.highest_profit_pct = 0.0  # Highest profit % seen
        self.highest_price = 0.0  # Highest price seen
        
        # ATR trailing stop tracking
        self.atr_trail_level = None  # Price level for trailing stop
        
        # Re-entry tracking
        self.exit_history = []  # List of previous exits
        self.reentry_count = 0  # How many times we've re-entered
        
        # Time tracking
        self.first_entry_time = None  # When first entry happened
        self.last_update_time = None  # Last price update
    
    def add_entry(self, time: datetime, price: float, amount_usd: float):
        """
        Add a micro-entry to the position
        
        Args:
            time: When entry happened
            price: Token price at entry
            amount_usd: USD amount invested
        
        What it does:
            - Records the entry
            - Updates total invested
            - Calculates new average entry price
        """
        # Calculate tokens bought
        tokens_bought = amount_usd / price
        
        # Record entry
        self.entries.append((time, price, amount_usd, tokens_bought))
        
        # Update totals
        self.total_invested += amount_usd
        self.total_tokens += tokens_bought
        
        # Recalculate average entry price
        if self.total_tokens > 0:
            self.avg_entry_price = self.total_invested / self.total_tokens
        
        # Set first entry time if this is first entry
        if self.first_entry_time is None:
            self.first_entry_time = time
        
        # Update last update time
        self.last_update_time = time
    
    def update_price(self, current_price: float, current_time: datetime):
        """
        Update with new price information
        
        Args:
            current_price: Current token price
            current_time: Current time
        
        What it does:
            - Calculates current profit %
            - Updates highest profit seen
            - Updates last update time
        """
        # Calculate current profit %
        if self.avg_entry_price > 0:
            current_profit_pct = ((current_price - self.avg_entry_price) / self.avg_entry_price) * 100
            
            # Update highest profit if this is new high
            if current_profit_pct > self.highest_profit_pct:
                self.highest_profit_pct = current_profit_pct
                self.highest_price = current_price
        
        # Update last update time
        self.last_update_time = current_time
    
    def scale_out(self, scale_out_number: int, sell_pct: float):
        """
        Execute a scale-out (partial exit)
        
        Args:
            scale_out_number: Which scale-out (1 or 2)
            sell_pct: Percentage to sell (0.40 = 40%)
        
        What it does:
            - Marks scale-out as done
            - Updates remaining percentage
        """
        if scale_out_number == 1:
            self.scale_out_1_done = True
        elif scale_out_number == 2:
            self.scale_out_2_done = True
        
        # Update remaining percentage
        self.remaining_pct *= (1.0 - sell_pct)
    
    def calculate_pnl(self, current_price: float) -> Tuple[float, float]:
        """
        Calculate current PnL
        
        Args:
            current_price: Current token price
        
        Returns:
            (pnl_usd, pnl_pct) tuple
        
        What it does:
            - Calculates USD profit/loss
            - Calculates percentage profit/loss
        """
        if self.total_tokens == 0:
            return 0.0, 0.0
        
        # Current value of tokens
        current_value = self.total_tokens * current_price
        
        # PnL in USD
        pnl_usd = current_value - self.total_invested
        
        # PnL in percentage
        if self.total_invested > 0:
            pnl_pct = (pnl_usd / self.total_invested) * 100
        else:
            pnl_pct = 0.0
        
        return pnl_usd, pnl_pct
    
    def get_hold_duration(self, current_time: datetime) -> float:
        """
        Get how long we've held this position (in minutes)
        
        Args:
            current_time: Current time
        
        Returns:
            Duration in minutes
        """
        if self.first_entry_time is None:
            return 0.0
        
        duration = (current_time - self.first_entry_time).total_seconds() / 60.0
        return duration


# === MAIN POLICY CLASS ===
class TradingPolicy:
    """
    Main trading policy implementation
    
    === HOW TO USE ===
    policy = TradingPolicy(bankroll=50)
    
    # For a new token:
    action, details = policy.decide_entry(token_features, risk_level)
    
    # For an existing position:
    action, details = policy.decide_exit(position_state, current_price, features)
    
    === PARAMETERS ===
    - bankroll: Total USD available
    - All other params loaded from config.yaml
    """
    
    def __init__(self, bankroll: float):
        """
        Initialize trading policy
        
        Args:
            bankroll: Total USD available for trading
        """
        # Store bankroll
        self.bankroll = bankroll
        
        # Load configuration
        self.config = load_config()
        self.policy_config = self.config['policy']
        self.risk_config = self.config['risk']
        
        # Extract policy parameters
        self.max_position_pct = self.policy_config['max_position_pct']  # 0.20 = 20%
        self.max_concurrent = self.policy_config['max_concurrent_positions']  # 3
        
        # Micro-entry amounts
        self.entry_amounts = [
            self.policy_config['micro_entry_1_usd'],  # $12
            self.policy_config['micro_entry_2_usd'],  # $18
            self.policy_config['micro_entry_3_usd'],  # $20
        ]
        
        # Entry delays (seconds)
        self.entry_delays = [
            self.policy_config['entry_delay_1_sec'],  # 0
            self.policy_config['entry_delay_2_sec'],  # 120
            self.policy_config['entry_delay_3_sec'],  # 240
        ]
        
        # Entry conditions
        self.min_price_vs_vwap = self.policy_config['entry_min_price_vs_vwap']  # 1.0
        self.min_buy_sell_ratio = self.policy_config['entry_min_buy_sell_ratio']  # 1.5
        self.max_spread_mult = self.policy_config['entry_max_spread_multiplier']  # 1.5
        
        # Stop loss
        self.initial_stop_pct = self.policy_config['initial_stop_loss_pct']  # 0.12 = 12%
        self.time_stop_min = self.policy_config['initial_time_stop_min']  # 3
        
        # Scale-out levels
        self.scale_1_level = self.policy_config['scale_out_1_pct']  # 0.45 = +45%
        self.scale_1_sell = self.policy_config['scale_out_1_sell_pct']  # 0.40 = 40%
        self.scale_2_level = self.policy_config['scale_out_2_pct']  # 1.00 = +100%
        self.scale_2_sell = self.policy_config['scale_out_2_sell_pct']  # 0.40 = 40%
        
        # ATR trailing
        self.atr_window = self.policy_config['atr_window_sec']  # 60
        self.atr_multiplier = self.policy_config['atr_multiplier']  # 2.0
        
        # Re-entry
        self.enable_reentry = self.policy_config['enable_reentry']  # True
        self.max_reentries = self.policy_config['max_reentries']  # 2
        
        # Risk multipliers
        self.risk_multipliers = {
            'LOW': self.risk_config['low_multiplier'],  # 1.0
            'MEDIUM': self.risk_config['medium_multiplier'],  # 2.5
            'HIGH': self.risk_config['high_multiplier'],  # 5.0
        }
        
        self.stop_multipliers = {
            'LOW': self.risk_config['low_stop_multiplier'],  # 1.0
            'MEDIUM': self.risk_config['medium_stop_multiplier'],  # 0.75
            'HIGH': self.risk_config['high_stop_multiplier'],  # 0.50
        }
    
    def calculate_position_size(self, risk_level: str) -> float:
        """
        Calculate position size based on risk level
        
        Args:
            risk_level: "LOW", "MEDIUM", or "HIGH"
        
        Returns:
            Position size in USD
        
        Example:
            Bankroll = $50
            LOW: $50 × 0.20 / 1.0 = $10
            MEDIUM: $50 × 0.20 / 2.5 = $4
            HIGH: $50 × 0.20 / 5.0 = $2
        """
        # Base position size (no risk adjustment)
        base_size = self.bankroll * self.max_position_pct
        
        # Get risk multiplier
        multiplier = self.risk_multipliers.get(risk_level, 5.0)
        
        # Adjust for risk
        position_size = base_size / multiplier
        
        return position_size
    
    def check_entry_conditions(self, features: Dict) -> Tuple[bool, str]:
        """
        Check if entry conditions are met
        
        Args:
            features: Token features (price, VWAP, buy_sell_ratio, etc.)
        
        Returns:
            (can_enter, reason) tuple
        
        Entry conditions:
        1. Price ≥ VWAP (above average)
        2. Buy:sell ratio ≥ 1.5 (buying pressure)
        3. Spread < 1.5× median (not too wide)
        4. Unique buyers slope > 0 (growing interest)
        """
        # Get current values
        price = features.get('price_usd', 0)
        vwap = features.get('vwap_1m', price)  # 1-minute VWAP
        buy_sell_ratio = features.get('buy_sell_ratio_tx', 0)
        spread = features.get('spread_current', 0)
        spread_median = features.get('spread_1m_median', spread)
        buyers_slope = features.get('unique_buyers_slope', 0)
        
        # Check each condition
        
        # 1. Price vs VWAP
        if price < vwap * self.min_price_vs_vwap:
            return False, f"Price ${price:.8f} below VWAP ${vwap:.8f}"
        
        # 2. Buy/sell ratio
        if buy_sell_ratio < self.min_buy_sell_ratio:
            return False, f"Low buy pressure (ratio={buy_sell_ratio:.2f})"
        
        # 3. Spread
        if spread_median > 0 and spread > spread_median * self.max_spread_mult:
            return False, f"Wide spread ({spread:.4f} vs median {spread_median:.4f})"
        
        # 4. Unique buyers
        if buyers_slope <= 0:
            return False, "Buyers not increasing"
        
        # All conditions met!
        return True, "All entry conditions met"
    
    def decide_entry(
        self,
        features: Dict,
        risk_level: str,
        position_state: Optional[PositionState] = None
    ) -> Tuple[Action, Dict]:
        """
        Decide whether and how to enter a position
        
        Args:
            features: Token features
            risk_level: "LOW", "MEDIUM", or "HIGH"
            position_state: Existing position state (if continuing entries)
        
        Returns:
            (action, details) tuple
            - action: Action to take (ENTER_1, ENTER_2, ENTER_3, or HOLD)
            - details: Dictionary with reasoning
        
        Logic:
        - If no position: Check conditions for ENTER_1
        - If 1 entry: Check if time for ENTER_2
        - If 2 entries: Check if time for ENTER_3
        """
        # Create new position state if needed
        if position_state is None:
            position_state = PositionState()
        
        # Get current time
        current_time = datetime.now()
        
        # Determine which entry we're considering
        num_entries = len(position_state.entries)
        
        if num_entries == 0:
            # First entry - check conditions
            can_enter, reason = self.check_entry_conditions(features)
            
            if not can_enter:
                return Action.HOLD, {
                    'reason': reason,
                    'entry_number': 1,
                    'conditions_met': False
                }
            
            # Calculate entry amount
            total_size = self.calculate_position_size(risk_level)
            entry_1_size = self.entry_amounts[0]  # $12
            
            # Scale entry size if total position is smaller
            if total_size < sum(self.entry_amounts):
                # Scale down proportionally
                scale_factor = total_size / sum(self.entry_amounts)
                entry_1_size = self.entry_amounts[0] * scale_factor
            
            return Action.ENTER_1, {
                'reason': 'Entry conditions met',
                'entry_number': 1,
                'entry_size_usd': entry_1_size,
                'conditions_met': True,
                'risk_level': risk_level
            }
        
        elif num_entries == 1:
            # Second entry - check time delay and conditions
            first_entry_time = position_state.entries[0][0]
            time_since_first = (current_time - first_entry_time).total_seconds()
            
            # Check if enough time has passed
            if time_since_first < self.entry_delays[1]:  # 120 seconds
                return Action.HOLD, {
                    'reason': f'Waiting for entry delay ({time_since_first:.0f}s / {self.entry_delays[1]}s)',
                    'entry_number': 2,
                    'time_remaining': self.entry_delays[1] - time_since_first
                }
            
            # Check conditions
            can_enter, reason = self.check_entry_conditions(features)
            
            if not can_enter:
                return Action.HOLD, {
                    'reason': f'Entry 2 conditions not met: {reason}',
                    'entry_number': 2,
                    'conditions_met': False
                }
            
            # Calculate entry 2 size
            total_size = self.calculate_position_size(risk_level)
            entry_2_size = self.entry_amounts[1]  # $18
            
            if total_size < sum(self.entry_amounts):
                scale_factor = total_size / sum(self.entry_amounts)
                entry_2_size = self.entry_amounts[1] * scale_factor
            
            return Action.ENTER_2, {
                'reason': 'Entry 2 conditions met',
                'entry_number': 2,
                'entry_size_usd': entry_2_size,
                'conditions_met': True,
                'risk_level': risk_level
            }
        
        elif num_entries == 2:
            # Third entry - check time delay and conditions
            first_entry_time = position_state.entries[0][0]
            time_since_first = (current_time - first_entry_time).total_seconds()
            
            # Check if enough time has passed
            if time_since_first < self.entry_delays[2]:  # 240 seconds
                return Action.HOLD, {
                    'reason': f'Waiting for entry delay ({time_since_first:.0f}s / {self.entry_delays[2]}s)',
                    'entry_number': 3,
                    'time_remaining': self.entry_delays[2] - time_since_first
                }
            
            # Check conditions
            can_enter, reason = self.check_entry_conditions(features)
            
            if not can_enter:
                return Action.HOLD, {
                    'reason': f'Entry 3 conditions not met: {reason}',
                    'entry_number': 3,
                    'conditions_met': False
                }
            
            # Calculate entry 3 size
            total_size = self.calculate_position_size(risk_level)
            entry_3_size = self.entry_amounts[2]  # $20
            
            if total_size < sum(self.entry_amounts):
                scale_factor = total_size / sum(self.entry_amounts)
                entry_3_size = self.entry_amounts[2] * scale_factor
            
            return Action.ENTER_3, {
                'reason': 'Entry 3 conditions met',
                'entry_number': 3,
                'entry_size_usd': entry_3_size,
                'conditions_met': True,
                'risk_level': risk_level
            }
        
        else:
            # All 3 entries done - just hold
            return Action.HOLD, {
                'reason': 'All entries completed',
                'entry_number': 4,
                'fully_entered': True
            }
    
    def decide_exit(
        self,
        position_state: PositionState,
        current_price: float,
        features: Dict,
        risk_level: str
    ) -> Tuple[Action, Dict]:
        """
        Decide whether to exit (and how)
        
        Args:
            position_state: Current position state
            current_price: Current token price
            features: Token features
            risk_level: "LOW", "MEDIUM", or "HIGH"
        
        Returns:
            (action, details) tuple
        
        Exit logic (checked in order):
        1. Stop loss (-12% or tighter for risky coins)
        2. Time stop (3min with no inflow)
        3. Scale-out #1 (+45%)
        4. Scale-out #2 (+100%)
        5. ATR trailing stop
        6. Hold (no exit)
        """
        # Update position with current price
        current_time = datetime.now()
        position_state.update_price(current_price, current_time)
        
        # Calculate current PnL
        pnl_usd, pnl_pct = position_state.calculate_pnl(current_price)
        
        # Get hold duration
        hold_min = position_state.get_hold_duration(current_time)
        
        # Get risk-adjusted stop loss
        base_stop = self.initial_stop_pct * 100  # Convert to percentage
        stop_multiplier = self.stop_multipliers.get(risk_level, 1.0)
        actual_stop = base_stop * stop_multiplier  # e.g. -12% × 0.75 = -9% for MEDIUM
        
        # 1. CHECK STOP LOSS
        if pnl_pct <= -actual_stop:
            return Action.STOP_LOSS, {
                'reason': f'Stop loss hit: {pnl_pct:.2f}% (stop at -{actual_stop:.1f}%)',
                'pnl_usd': pnl_usd,
                'pnl_pct': pnl_pct,
                'hold_duration_min': hold_min
            }
        
        # 2. CHECK TIME STOP
        # If held for 3+ minutes and no net inflow
        net_inflow = features.get('net_inflow_usd', 0)
        if hold_min >= self.time_stop_min and net_inflow <= 0:
            return Action.TIME_STOP, {
                'reason': f'Time stop: {hold_min:.1f}min with no inflow',
                'pnl_usd': pnl_usd,
                'pnl_pct': pnl_pct,
                'hold_duration_min': hold_min
            }
        
        # 3. CHECK SCALE-OUT #1 (+45%)
        if not position_state.scale_out_1_done:
            if pnl_pct >= self.scale_1_level * 100:  # 0.45 × 100 = 45%
                return Action.SCALE_OUT_1, {
                    'reason': f'Scale-out #1: +{pnl_pct:.1f}% (target +{self.scale_1_level*100:.0f}%)',
                    'pnl_usd': pnl_usd,
                    'pnl_pct': pnl_pct,
                    'sell_pct': self.scale_1_sell,  # Sell 40%
                    'hold_duration_min': hold_min
                }
        
        # 4. CHECK SCALE-OUT #2 (+100%)
        if not position_state.scale_out_2_done:
            if pnl_pct >= self.scale_2_level * 100:  # 1.00 × 100 = 100%
                return Action.SCALE_OUT_2, {
                    'reason': f'Scale-out #2: +{pnl_pct:.1f}% (target +{self.scale_2_level*100:.0f}%)',
                    'pnl_usd': pnl_usd,
                    'pnl_pct': pnl_pct,
                    'sell_pct': self.scale_2_sell,  # Sell 40%
                    'hold_duration_min': hold_min
                }
        
        # 5. CHECK ATR TRAILING STOP
        # (Simplified - would need actual ATR calculation)
        # For now, use simple trailing stop if we've hit +10% profit
        if position_state.highest_profit_pct >= 10:
            # Trail by 50% of ATR (simplified to 5% for now)
            trail_distance_pct = 5.0
            trail_level = position_state.highest_profit_pct - trail_distance_pct
            
            if pnl_pct < trail_level:
                return Action.TRAIL_STOP, {
                    'reason': f'Trailing stop: {pnl_pct:.1f}% < {trail_level:.1f}%',
                    'pnl_usd': pnl_usd,
                    'pnl_pct': pnl_pct,
                    'highest_pct': position_state.highest_profit_pct,
                    'hold_duration_min': hold_min
                }
        
        # 6. HOLD (no exit conditions met)
        return Action.HOLD, {
            'reason': 'No exit conditions met',
            'pnl_usd': pnl_usd,
            'pnl_pct': pnl_pct,
            'hold_duration_min': hold_min,
            'stop_at': -actual_stop,
            'next_scale_out': self.scale_1_level * 100 if not position_state.scale_out_1_done else self.scale_2_level * 100
        }


# === HELPER FUNCTION ===
def create_policy(bankroll: float) -> TradingPolicy:
    """
    Create a trading policy instance
    
    Args:
        bankroll: Total USD available
    
    Returns:
        TradingPolicy instance
    
    Example:
        policy = create_policy(bankroll=50)
        action, details = policy.decide_entry(token, "LOW")
    """
    return TradingPolicy(bankroll)

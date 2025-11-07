# STRATEGY SPEC SCHEMA v1.0
# Complete YAML specification for memecoin trading strategies

meta:
  # Strategy metadata
  name: string              # REQUIRED: Strategy name
  version: string           # REQUIRED: Version (semantic versioning)
  author: string            # REQUIRED: Strategy author
  description: string       # REQUIRED: What this strategy does
  tags: list[string]        # Optional: Tags for categorization
  created_at: datetime      # Auto-filled
  updated_at: datetime      # Auto-filled

feature_defs:
  # Define custom features used in signals
  # Each feature is computed from raw market data
  - name: string           # Feature identifier (used in signals)
    type: enum[            # Feature type
      price_action,        # OHLCV-based
      volume,              # Volume/flow metrics
      microstructure,      # Order flow, buy/sell pressure
      liquidity,           # LP, FDV, depth metrics
      whale,               # Large holder movements
      technical,           # RSI, MACD, etc.
      regime              # Market regime classification
    ]
    params:                # Feature-specific parameters
      window: int          # Lookback window (in candles/minutes)
      threshold: float     # Optional threshold
      aggregation: enum[mean, sum, max, min, std, percentile]
    formula: string        # Optional: Custom formula (Python expression)
    
signals:
  # Trading signals that trigger actions
  # Signals are boolean conditions based on features
  entry_long:              # Conditions to enter long position
    - condition: string    # Boolean expression using features
      confidence: float    # 0.0-1.0: Signal confidence
      required: bool       # If true, must be satisfied
      
  entry_short:             # Conditions to enter short (if supported)
    - condition: string
      confidence: float
      required: bool
      
  exit_long:               # Conditions to exit long position
    - condition: string
      confidence: float
      required: bool
      
  exit_short:              # Conditions to exit short position
    - condition: string
      confidence: float
      required: bool
      
  filters:                 # Pre-flight filters (reject before signals)
    - condition: string    # Must all pass
      reason: string       # Rejection reason

entries:
  # Entry logic and timing
  mode: enum[aggressive, conservative, scaled]
  min_confidence: float    # Minimum combined confidence to enter
  entry_delay: int         # Candles to wait after signal
  max_entries_per_hour: int
  cooldown_after_exit: int # Minutes before re-entering same mint
  require_volume_spike: bool
  require_liquidity_min: float

exits:
  # Exit logic
  mode: enum[signal, target, trailing, time]
  
  # Target-based exits
  take_profit_pct: float   # % gain to take profit
  stop_loss_pct: float     # % loss to cut
  
  # Trailing stop
  trailing_stop_activation: float  # % gain before activating
  trailing_stop_distance: float    # % from peak
  
  # Time-based
  max_hold_time: int       # Minutes (0 = no limit)
  
  # Signal-based
  use_exit_signals: bool   # Use exit_long/exit_short signals
  
  # Partial exits
  partial_exits: list[     # Scale out at targets
    target_pct: float
    exit_pct: float        # % of position to exit
  ]

risk:
  # Risk management rules
  max_position_size: float         # Max % of bankroll per trade
  max_concurrent_positions: int    # Max open positions
  max_daily_loss: float            # Max % loss per day (circuit breaker)
  max_drawdown: float              # Max % drawdown before pause
  max_position_exposure: float     # Max % of bankroll at risk
  
  # Per-trade limits
  min_reward_risk_ratio: float     # Min R:R to take trade
  max_slippage_pct: float          # Max acceptable slippage
  
  # Liquidity requirements
  min_liquidity_usd: float         # Min pool liquidity
  max_impact_pct: float            # Max price impact allowed
  
  # Hazard detection
  rug_detection: bool              # Auto-exit on rug signals
  circuit_breaker_enabled: bool    # Hard stop on anomalies

position_sizing:
  # How to size positions
  method: enum[fixed, kelly, volatility_scaled, confidence_scaled]
  base_size_pct: float            # Base position size (% of bankroll)
  kelly_fraction: float           # If method=kelly (typically 0.25)
  volatility_lookback: int        # If method=volatility_scaled
  min_size_pct: float            # Floor
  max_size_pct: float            # Ceiling
  scale_with_confidence: bool    # Adjust size by signal confidence

cooldowns:
  # Time restrictions
  min_time_between_trades: int   # Seconds
  per_mint_cooldown: int         # Seconds before re-entering same mint
  after_loss_cooldown: int       # Seconds after losing trade
  after_stop_loss_cooldown: int  # Seconds after stop loss hit

slippage:
  # Slippage modeling and limits
  model: enum[fixed, adaptive, historical]
  fixed_pct: float              # If model=fixed
  adaptive_liquidity_factor: float  # If model=adaptive
  max_allowed_pct: float
  reject_on_excess: bool        # Reject trade if slippage > max

execution:
  # How trades are executed
  order_type: enum[market, limit, twap]
  
  # For limit orders
  limit_offset_bps: int         # Basis points from mid
  limit_timeout: int            # Seconds before cancel
  
  # For TWAP
  twap_duration: int           # Seconds to spread order
  twap_slices: int             # Number of child orders
  
  # Routing
  prefer_dex: list[string]     # Preferred DEXes in order
  max_hops: int                # Max route hops

eval_metrics:
  # Metrics to track for this strategy
  primary: string              # Primary metric to optimize (e.g., 'sharpe_ratio')
  objectives:                  # Multi-objective optimization
    - metric: string           # net_pnl, sharpe_ratio, win_rate, max_dd, etc.
      weight: float            # Importance weight
      target: float            # Target value
      
  thresholds:                  # Pass/fail criteria
    min_sharpe: float
    max_drawdown: float
    min_win_rate: float
    min_profit_factor: float
    max_exposure_pct: float

ablation_tests:
  # A/B testing configurations
  variants: list[
    name: string               # Variant name
    modify: dict               # Parameters to modify
    allocation: float          # % of trades to test
  ]

# EXAMPLE EXPRESSIONS IN CONDITIONS:
# 
# Features available in conditions:
# - price.close, price.open, price.high, price.low
# - volume.total, volume.buy, volume.sell
# - volume.buy_sell_ratio
# - rsi.14 (14-period RSI)
# - liquidity.usd, liquidity.fdv_ratio
# - whale.net_flow_5m, whale.top5_pct
# - flow.spike_p95 (95th percentile spike)
# - breakout.5m (5-minute breakout)
#
# Operators: >, <, >=, <=, ==, and, or, not
# Functions: abs(), max(), min(), avg(), pct_change()
#
# Example conditions:
# - "breakout.5m and rsi.14 < 30"
# - "volume.buy_sell_ratio > 2.0 and liquidity.usd > 10000"
# - "whale.net_flow_5m > 1000 and pct_change(liquidity.usd, 60m) > 0.10"
# - "price.close > price.high[-5] and volume.total > avg(volume.total, 20)"

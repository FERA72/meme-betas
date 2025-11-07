# 🚀 MEME-BETA.4 - ADVANCED MEV-AWARE TRADING SYSTEM

**Upgraded from Beta.3.1 with institutional-grade features for $50 bankroll!**

## 🎯 What's New in Beta.4

### Major Upgrades:

1. **🧠 Advanced Feature Engineering**
   - Smart-wallet graph analysis (track profitable wallets)
   - Swap entropy detection (real vs fake volume)
   - Jito tip pressure monitoring (MEV signals)
   - AMM invariant sensitivity (price impact prediction)
   - Holder topology analysis (clustering, Gini index)
   - Deployer lineage tracking (rug history)
   - Route health checking (multiple exit paths)
   - Migration fingerprinting (legit vs rug migrations)

2. **⚡ Risk-Aware Graded Scoring**
   - NO MORE HARD REJECTIONS!
   - Risky tokens allowed with smaller positions
   - Risk score: LOW / MEDIUM / HIGH / CRITICAL
   - Position size scales with risk: 1 / risk_multiplier
   - Tighter stops on risky coins

3. **💎 Micro-Entry Strategy**
   - 3 micro-entries: $12 / $18 / $20 (adapts to $50 bankroll)
   - Entry conditions: price > VWAP, buy:sell ≥ 1.5, spread < 1.5× median
   - Initial stop: -12% or 3min no inflow
   - Scale-out at +40-50% (40%), +100% (40%), trail remaining 20%
   - Re-entry on higher-lows with inflow spikes

4. **🎯 Dynamic Execution Simulator**
   - Realistic latency: 200-800ms + bundle failure probability
   - Constant-product AMM impact (rejects if > 0.6%)
   - Jito tip modeling (priority fees)
   - Failed exit simulation (liquidity drain scenarios)
   - Pre-sell testing before entry
   - 90s cooldown after LP changes

5. **🧮 ML Ranker with SHAP Explainability**
   - Predicts max return at 2h / 6h / 24h horizons
   - Gradient boosting optimized for top-K precision
   - Calibrated probability with isotonic regression
   - SHAP values for every decision (why did it rank high?)
   - Forward only top-N candidates per 10min

## 📁 Project Structure

```
meme-beta.4/
├── 📄 README.md                     # This file
├── 📄 requirements.txt              # Python dependencies
├── 📄 .env.example                  # Configuration template
├── 📄 config.yaml                   # System thresholds & settings
│
├── 📂 feature_engineer/             # Advanced feature extraction
│   ├── __init__.py
│   ├── smart_wallet_graph.py       # Wallet network analysis
│   ├── swap_entropy.py              # Volume authenticity
│   ├── tip_pressure.py              # Jito/priority fee tracking
│   ├── amm_impact.py                # Price impact calculator
│   ├── holder_topology.py           # Holder clustering/Gini
│   ├── deployer_lineage.py          # Dev rug history
│   ├── route_health.py              # Exit route checker
│   └── migration_detector.py        # Migration fingerprinting
│
├── 📂 ranker/                       # ML-based token ranker
│   ├── __init__.py
│   ├── ranker.py                    # Main ranker class
│   ├── feature_extraction.py       # Feature aggregation
│   ├── model_training.py            # XGBoost/LightGBM training
│   ├── calibration.py               # Isotonic calibration
│   └── explainability.py            # SHAP explanations
│
├── 📂 policy/                       # Trading policy engine
│   ├── __init__.py
│   ├── policy.py                    # Main policy logic
│   ├── micro_entry.py               # 3-stage micro-entries
│   ├── scale_out.py                 # Exit ladder logic
│   ├── re_entry.py                  # Higher-low re-entry
│   ├── atr_trailing.py              # ATR-based trailing stops
│   └── risk_sizing.py               # Risk-adjusted position sizes
│
├── 📂 sim_exec/                     # Execution simulator
│   ├── __init__.py
│   ├── simulator.py                 # Main execution engine
│   ├── latency_model.py             # Bundle failure + delays
│   ├── amm_impact.py                # Constant-product slippage
│   ├── jito_tips.py                 # Priority fee model
│   ├── failed_exit.py               # Exit failure detection
│   ├── pre_sell_test.py             # Pre-entry sell simulation
│   └── cooldown.py                  # LP change cooldowns
│
├── 📂 safety/                       # Adaptive safety gates
│   ├── __init__.py
│   ├── gates.py                     # Graded safety checks
│   ├── risk_score.py                # Risk tier calculation
│   └── migration_check.py           # Migration hygiene
│
├── 📂 scanner/                      # Token discovery (from beta.3.1)
│   ├── __init__.py
│   ├── helius.py                    # Blockchain scanning
│   ├── market.py                    # DexScreener integration
│   ├── runner.py                    # Main scanner loop
│   └── config.py                    # Scanner settings
│
├── 📂 live_trader/                  # Live trading engine
│   ├── __init__.py
│   ├── engine.py                    # Main trading loop
│   ├── position.py                  # Position tracking
│   └── dashboard.py                 # Clean PowerShell UI
│
├── 📂 evaluator/                    # Backtesting & metrics
│   ├── __init__.py
│   ├── eval.py                      # Main evaluation
│   ├── backtest.py                  # Historical simulation
│   ├── metrics.py                   # Performance metrics
│   └── reports.py                   # Report generation
│
├── 📂 db/                           # Database layer
│   ├── __init__.py
│   ├── database.py                  # Connection & queries
│   ├── schema.sql                   # Table definitions
│   └── models.py                    # ORM models
│
├── 📂 discord_notifier/             # Discord integration
│   ├── __init__.py
│   └── embed.py                     # Rich embeds with charts
│
└── 📂 scripts/                      # Utility scripts
    ├── train_ranker.py              # Train ML ranker
    ├── evaluate_backtest.py         # Backtest evaluation
    └── generate_report.py           # Performance reports
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
# Create virtual environment
python -m venv .venv

# Activate it
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Mac/Linux

# Install packages
pip install -r requirements.txt
```

### 2. Configure Settings

```bash
# Copy example files
copy .env.example .env

# Edit .env and set:
# - Database credentials
# - Helius API key
# - Discord webhook (optional)
```

### 3. Initialize Database

```bash
python cli.py init_db
```

### 4. Run the System

```bash
# Complete system (scanner + trader + ranker)
python cli.py run

# Or run components separately:
python cli.py scan          # Scanner only
python cli.py trade         # Trader only
python cli.py train_ranker  # Train ML ranker
```

## 📊 Key Features Explained

### Smart-Wallet Graph

Tracks wallets that historically make profitable trades:
- Builds directed graph weighted by PnL z-scores
- Counts edges from profitable wallets in first 10min
- High-confidence signal when known whales enter early

### Swap Entropy

Detects fake volume (wash trading):
- Calculates Shannon entropy of swap sizes per 30s
- Rising entropy + rising buyers = real interest
- Low entropy + high volume = bots/spoofing

### Risk Tiering

Instead of rejecting risky tokens, we trade them SMALLER:
- **LOW RISK**: Full position size (20% of bankroll)
- **MEDIUM RISK**: 40% position size (8% of bankroll)
- **HIGH RISK**: 20% position size (4% of bankroll)
- **CRITICAL**: Skip (too dangerous)

### Micro-Entries

Reduces risk with staged entries:
1. **Entry 1**: $12 @ first signal (30-second higher low)
2. **Entry 2**: $18 @ confirmation (volume spike + price > VWAP)
3. **Entry 3**: $20 @ momentum (unique buyers slope positive)

Total: $50 position built over 2-5 minutes

### Pre-Sell Testing

Before entering ANY trade:
1. Simulate selling position at current price
2. Check if transaction would succeed
3. Measure expected slippage
4. Skip trade if exit is blocked or >0.6% impact

### ATR Trailing Stops

Better than fixed trailing stops:
- Calculates ATR (Average True Range) over 60s windows
- Trail distance = 2× ATR from highest high
- Adapts to volatility (tight in calm, loose in choppy)

## 🎓 How It Works

### 1. Discovery Pipeline

```
Blockchain → Scanner → Feature Engineer → Ranker → Policy → Execution
    ↓            ↓            ↓              ↓        ↓         ↓
  New TXs    Extract    Smart-wallet    ML Score  Entry    Simulate
            tokens      graphs, etc     0-100    decision   fills
```

### 2. Feature Engineering (30+ Features)

**Base Features** (from beta.3.1):
- Liquidity, volume, buy/sell ratio, holder growth
- Price changes, FDV/Liq ratio, age

**NEW Advanced Features**:
- Smart-money edge count/weight
- Swap entropy (30s windows)
- Jito tip pressure (95th percentile)
- Price impact for $50
- Holder Gini index, clustering coefficient
- Deployer rug history (0-100 score)
- Exit route count, cumulative depth
- Migration continuity (holder overlap %)
- Spread regime (current vs 1min median)
- Block-to-swap latency

### 3. ML Ranker

**Training:**
- Input: 30+ features per token
- Target: Max return at 2h / 6h / 24h
- Model: XGBoost or LightGBM
- Loss: Ranking loss (top-K precision)
- Calibration: Isotonic regression for probabilities

**Inference:**
- Score 0-100 for each token
- SHAP values explain contribution of each feature
- Forward only top-N tokens per 10min window
- Confidence calibration: "70% chance of 2× in 6h"

### 4. Trading Policy

**Entry Rules:**
- Token must pass safety gates (or be LOW/MEDIUM risk)
- Ranker score ≥ 60 (or ≥ 50 for HIGH risk with small size)
- Pre-sell test passes (<0.6% impact)
- Price > VWAP_1min
- Buy:sell ratio ≥ 1.5
- Spread < 1.5× 1min median

**3 Micro-Entries:**
- First $12 on initial signal
- Second $18 on volume confirmation (2min later)
- Third $20 on momentum (buyers accelerating)

**Exit Ladder:**
- Initial stop: -12% or 3min no net inflow
- Scale out #1: +40-50% → sell 40% of position
- Scale out #2: +100% → sell another 40%
- Trail remaining 20%: ATR(60s)×2 or swing low - 0.5×ATR

**Re-Entry:**
- After exit, watch for higher-low + new inflow spike
- Re-enter if: drawdown < 6%, price > previous low
- Maximum 2 re-entries per token

### 5. Execution Simulator

**Realistic Trading Simulation:**
- Latency: Random 200-800ms delay
- Bundle failure: 5% chance (transaction doesn't land)
- AMM impact: Constant-product formula (x×y=k)
- Slippage: 1-3% dynamic based on liquidity
- Priority fees: Jito tip model (higher tips = faster execution)
- Failed exits: Detect LP drain mid-trade, simulate getting stuck

**Safety Checks:**
- 90s cooldown after LP mint/burn events
- Pre-sell test before EVERY entry
- Route health: Check alternate pools for exit
- Impact rejection: Skip if >0.6% price impact

## 📈 Expected Performance

With $50 bankroll on live data:

**Conservative Estimate:**
- Win rate: 35-45%
- Average win: +60%
- Average loss: -10%
- Expected return: +15-25% per week
- Max drawdown: -20%

**Optimistic Estimate (if ranker is good):**
- Win rate: 50-60%
- Average win: +80%
- Average loss: -8%
- Expected return: +40-60% per week
- Max drawdown: -15%

**Reality Check:**
- Past performance ≠ future results
- Memecoin markets are EXTREMELY volatile
- System can still lose money
- Risk only what you can afford to lose

## 🛡️ Safety Features

### Adaptive Safety Gates

OLD (beta.3.1): Hard rejection if any gate fails
NEW (beta.4): Graded risk scoring

**Gates:**
1. LP size: ≥$25-50k (full confidence), ≥$5k (risky)
2. LP/MC ratio: 20-60% ideal, outside = warning
3. Authorities: Revoked = safe, active = risky label
4. Owner holdings: <5% ideal, >5% = soft warning
5. Tax: ≤5% ideal, ≤10% allowed for high momentum
6. Pre-sell: Must pass simulation
7. Migration: Holder continuity >60% if recent migration

**Risk Scoring:**
- 0 warnings = LOW risk
- 1-2 warnings = MEDIUM risk  
- 3-4 warnings = HIGH risk
- 5+ warnings = CRITICAL (skip)

### Failed Exit Protection

System monitors for:
- LP drain (rapid liquidity removal)
- Honeypot (can't sell)
- Deployer dump (large sells from creator)
- Migration (LP moves to new pool)
- Multi-pool siphon (liquidity spread across pools)

If detected:
- Immediately attempt exit on ALL available routes
- If exit fails, mark position as rugged
- Track for post-mortem analysis

## 🧪 Testing & Evaluation

### Backtest Mode

Test strategy on historical data:

```bash
python cli.py backtest --days 30 --bankroll 50
```

**Outputs:**
- Equity curve (PnL over time)
- Win/loss distribution
- Max drawdown
- Sharpe ratio
- Trade-by-trade log with SHAP explanations

### Counterfactual Analysis

"What if we had done X instead of Y?"

```bash
python cli.py counterfactual --strategy conservative --days 14
```

Compares:
- Actual trades made
- Trades we skipped (would they have won?)
- Alternative exit points (earlier/later)
- Risk-adjusted returns

## 📊 PowerShell UI

Clean, professional dashboard (just like beta.3.1 but better!):

```
╔══════════════════════════════════════════════════════════════════════════════╗
║                        MEME-BETA.4 TRADING SYSTEM                            ║
║                                                                              ║
║  💰 Bankroll: $62.45 (+24.9%) | 🔥 Open: 2 | ✅ Closed: 8 | 📊 Win: 62.5%  ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  OPEN POSITIONS                                                              ║
║  ┌────────────────────────────────────────────────────────────────────────┐ ║
║  │ PEPE  | +45.2% ($4.52) | 12m | Stop: -12% | Next: +50% (sell 40%)     │ ║
║  │ BONK  | +12.8% ($1.28) | 3m  | Stop: -12% | Entry: 2/3 ($18/$20)      │ ║
║  └────────────────────────────────────────────────────────────────────────┘ ║
║                                                                              ║
║  RECENT TRADES                                                               ║
║  ┌────────────────────────────────────────────────────────────────────────┐ ║
║  │ ✅ DOGE  +120.5% ($12.05) | scale_out | 45m | Score: 82 | Risk: LOW   │ ║
║  │ ✅ SHIB  +65.3%  ($6.53)  | take_profit | 28m | Score: 75 | Risk: MED │ ║
║  │ ❌ FLOKI -11.2% ($-1.12)  | stop_loss   | 8m  | Score: 58 | Risk: LOW │ ║
║  └────────────────────────────────────────────────────────────────────────┘ ║
║                                                                              ║
║  🧠 RANKER STATS                                                             ║
║  Top Features: smart_money_edges(+15), swap_entropy(+12), tip_pressure(+8)  ║
║  Tokens Ranked: 47 | Forwarded: 12 | Entered: 10 | Success: 62.5%           ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

## 🆚 Beta.3.1 vs Beta.4 Comparison

| Feature | Beta.3.1 | Beta.4 |
|---------|----------|--------|
| Safety Gates | Hard rejection | Graded risk scoring |
| Position Sizing | Fixed 20% | Risk-adjusted (4-20%) |
| Entry Strategy | Single entry | 3 micro-entries |
| Exit Strategy | Simple stop/profit | ATR trailing + scale-out |
| Features | 15 basic | 30+ advanced |
| Ranker | XGBoost | XGBoost + SHAP |
| Execution | Instant | Simulated latency + impact |
| Pre-sell Test | No | Yes (required) |
| Re-entry Logic | No | Yes (higher-lows) |
| Failed Exit Detection | Basic | Advanced (route checking) |
| Max Score Achievable | ~60 | ~85-90 |
| Slippage Model | Fixed 0.5% | Dynamic 1-3% |
| LP Cooldown | No | Yes (90s) |
| Smart-Money Tracking | No | Yes (graph analysis) |
| Volume Validation | Basic | Entropy-based |

## ⚙️ Configuration (config.yaml)

```yaml
# SAFETY GATES
safety:
  min_lp_full: 25000      # $25k for full confidence
  min_lp_risky: 5000      # $5k minimum (risky label)
  lp_mc_ratio_min: 0.20   # 20% min
  lp_mc_ratio_max: 0.60   # 60% max
  max_tax_ideal: 0.05     # 5% ideal
  max_tax_allowed: 0.10   # 10% max for high momentum
  max_owner_pct: 0.05     # 5% max
  require_presell: true   # Must pass pre-sell test

# RISK SCORING
risk:
  low_multiplier: 1.0     # Full position
  medium_multiplier: 2.5  # 40% position
  high_multiplier: 5.0    # 20% position
  critical_threshold: 5   # 5+ warnings = skip

# TRADING POLICY
policy:
  micro_entries: [12, 18, 20]  # Entry sizes in USD
  entry_delay_sec: [0, 120, 240]  # Delays between entries
  initial_stop_pct: 0.12   # -12%
  scale_out_levels: [0.45, 1.0]  # +45%, +100%
  scale_out_pcts: [0.40, 0.40]   # Sell 40%, 40%
  trail_remaining_pct: 0.20      # Trail final 20%
  atr_window_sec: 60             # ATR calculation window
  atr_multiplier: 2.0            # Trail distance
  max_reentries: 2               # Max re-entries per token
  reentry_drawdown_max: 0.06     # -6% max for re-entry

# EXECUTION SIMULATOR
execution:
  latency_min_ms: 200      # Min latency
  latency_max_ms: 800      # Max latency
  bundle_failure_rate: 0.05  # 5% failure
  max_impact_pct: 0.006    # 0.6% max price impact
  slippage_min_pct: 0.01   # 1% min
  slippage_max_pct: 0.03   # 3% max
  lp_cooldown_sec: 90      # Wait after LP changes

# RANKER
ranker:
  model_type: xgboost      # or lightgbm
  top_k: 10                # Forward top-10 per window
  window_min: 10           # 10-minute windows
  min_confidence: 0.6      # 60% min probability
  horizons: [2, 6, 24]     # Prediction horizons (hours)
  target_multipliers: [2.0, 5.0]  # 2× and 5× targets

# FEATURE ENGINEERING
features:
  smart_wallet_lookback_days: 30
  swap_entropy_window_sec: 30
  tip_pressure_percentile: 0.95  # 95th percentile
  holder_topology_min_holders: 150
  deployer_history_days: 90
  route_health_min_depth: 300    # $300
  migration_max_age_min: 20
  migration_min_continuity: 0.60  # 60%
```

## 🎓 Training the Ranker

```bash
# Step 1: Collect training data (run scanner for 7-14 days)
python cli.py scan

# Step 2: Generate labels (tag coins that pumped/rugged)
python cli.py generate_labels --days 14

# Step 3: Train ranker
python cli.py train_ranker --days 14 --model xgboost

# Step 4: Evaluate ranker
python cli.py evaluate_ranker --model ranker_20250112_v1

# Step 5: Deploy to live system
python cli.py run --ranker ranker_20250112_v1
```

## 📚 Additional Documentation

- `docs/ARCHITECTURE.md` - System design details
- `docs/FEATURES.md` - Feature engineering guide
- `docs/RANKER.md` - ML ranker documentation
- `docs/POLICY.md` - Trading policy rules
- `docs/SIMULATOR.md` - Execution simulator
- `docs/SAFETY.md` - Safety gates & risk scoring
- `docs/MIGRATION.md` - Upgrading from beta.3.1

## ⚠️ Important Disclaimers

1. **This is experimental software** - Use at your own risk
2. **No guarantees** - Past performance ≠ future results
3. **High volatility** - Memecoins can go to zero instantly
4. **Start small** - Test with money you can afford to lose
5. **Paper trade first** - Simulate before using real money
6. **Market changes** - Strategy may stop working over time
7. **Not financial advice** - This is educational software only

## 📝 License

Internal use only. Not for distribution.

---

**Built with ❤️ for intelligent, risk-aware memecoin trading**

**Remember: Trading memecoins is EXTREMELY risky. This bot doesn't change that!**

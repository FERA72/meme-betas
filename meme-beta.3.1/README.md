# 🧠 MEME-BETA.3.1 - ML Learning Agent for Memecoin Trading

**A machine-learning agent that learns continuously from Beta.2's data and executes live-only simulations.**

## 🎯 What This Does

Beta.3.1 is a **true ML learning system** that:

1. ✅ **Reads Beta.2's stored data** - All coin discoveries, scores, market metrics
2. ✅ **Learns continuously** - Imitation + Offline RL + Online refinement
3. ✅ **Simulates live-only** - No future candles, strict causality
4. ✅ **Validates time-ordering** - Built-in checks for data leakage
5. ✅ **Trains & tests** - Reproducible experiments with full metrics
6. ✅ **Explains decisions** - "Why" logs for every trade
7. ✅ **Detects rugs** - LP drain, migration, honeypot detection
8. ✅ **Saves everything** - No data loss between sessions

## 🔑 Key Differences from Beta.3

| Feature | Beta.3 | Beta.3.1 |
|---------|--------|----------|
| Data Source | Manual YAML strategies | Beta.2's discovered coins |
| Learning | Strategy-based | ML-based (imitation + RL) |
| Live Sim | Uses all data | **Strict live-only** (no future) |
| Causality | Not enforced | **Verified with timestamps** |
| Explainability | None | Full decision logs |
| Integration | API-based | Direct Beta.2 data pipeline |

## 📁 Project Structure

```
meme-beta.3.1/
│
├── 📄 README.md                    # This file
├── 📄 ARCHITECTURE.md              # Detailed design docs
├── 📄 requirements.txt             # Python dependencies
├── 📄 .env.example                 # Environment template
├── 📄 cli.py                       # Command-line interface
│
├── 📂 data_manager/                # Beta.2 data ingestion
│   ├── __init__.py
│   ├── etl.py                      # Extract, Transform, Load
│   └── normalizer.py               # Data normalization
│
├── 📂 feature_engineer/            # Time-series features
│   ├── __init__.py
│   ├── features.py                 # Feature extraction
│   └── risk_metrics.py             # Risk calculations
│
├── 📂 model_core/                  # ML training & inference
│   ├── __init__.py
│   ├── imitation.py                # Imitation learning
│   ├── offline_rl.py               # Offline RL (CQL/BCQ)
│   ├── online_rl.py                # Online refinement
│   └── ensemble.py                 # Multi-model ensemble
│
├── 📂 sim_engine/                  # Live simulation
│   ├── __init__.py
│   ├── simulator.py                # Main simulation engine
│   ├── causality_check.py          # Time-ordering validator
│   └── sandbox.py                  # Test environment
│
├── 📂 evaluator/                   # Testing & metrics
│   ├── __init__.py
│   ├── metrics.py                  # Performance metrics
│   ├── cross_val.py                # Cross-validation
│   └── comparator.py               # Model comparison
│
├── 📂 checkpoint_manager/          # Model versioning
│   ├── __init__.py
│   └── manager.py                  # Save/load models
│
├── 📂 safety/                      # Exit logic & protection
│   ├── __init__.py
│   ├── exit_logic.py               # Stop loss, take profit
│   └── rug_detection.py            # Rug detection
│
├── 📂 explainability/              # Decision transparency
│   ├── __init__.py
│   └── logger.py                   # "Why" decision logs
│
├── 📂 db/                          # Database layer
│   ├── __init__.py
│   ├── schema.sql                  # Database schema
│   └── models.py                   # ORM models
│
└── 📂 scripts/                     # Utility scripts
    ├── train_offline.py            # Offline training
    ├── evaluate_model.py           # Model evaluation
    ├── simulate_live.py            # Live simulation
    └── compare_models.py           # Model comparison
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
# Create virtual environment
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

# Install packages
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
# Copy example file
cp .env.example .env

# Edit .env and add:
# - Database credentials
# - Beta.2 data path
# - Model storage path
```

**IMPORTANT:** Open `.env` and fill in **REPLACE_ME** values!

### 3. Initialize Database

```bash
python cli.py init_db
```

This creates all tables needed for the system.

### 4. Import Beta.2 Data

```bash
python cli.py import_beta2 --path "C:\path\to\beta.2\data"
```

This reads Beta.2's coin discoveries and imports them.

### 5. Train Your First Model

```bash
python scripts/train_offline.py --days 14 --model-type imitation
```

This trains an imitation learning model on 14 days of data.

### 6. Evaluate the Model

```bash
python scripts/evaluate_model.py --model-id model_20250110_v1
```

This tests the model and generates a report with metrics.

### 7. Run Live Simulation

```bash
python scripts/simulate_live.py --model-id model_20250110_v1 --bankroll 10000
```

This starts a live simulation (paper trading) with strict causality.

### 8. Compare Multiple Models

```bash
python scripts/compare_models.py --models model_v1,model_v2,model_v3 --days 7
```

This runs A/B testing to find the best model.

## 🧠 How It Works

### Learning Pipeline

```
Beta.2 Data → Feature Engineering → Model Training → Evaluation → Live Sim
     ↓              ↓                      ↓              ↓          ↓
  Coins,       Time-series            Imitation        Test on    Real-time
  Scores,      features,              + Offline RL     holdout    decisions
  Market       risk metrics           + Online RL      data       (no future)
```

### 1. Data Ingestion

The system reads Beta.2's stored data:
- Coin discoveries (mint, timestamp, initial score)
- Market metrics (liquidity, volume, holders)
- Safety flags (LP lock, authorities, deployer)
- Price action (OHLCV candles)

**IMPORTANT:** All data is timestamped. The system NEVER uses future data.

### 2. Feature Engineering

Creates time-series features from raw data:
- **Price features**: Returns, volatility, momentum
- **Volume features**: Trends, spikes, buy/sell ratio
- **Liquidity features**: LP growth, stability, FDV ratio
- **Holder features**: Growth rate, distribution
- **Safety features**: Risk scores, authority status
- **Market regime**: FRESH vs YOUNG detection

All features are calculated **causally** (only using past data).

### 3. Model Training

Three learning approaches:

**A) Imitation Learning**
- Learns from profitable behaviors in Beta.2 data
- "If Beta.2 scored this coin high and it went up, learn that pattern"
- Fast training, good for initial models

**B) Offline RL**
- Learns from reward signals (PnL, risk, volatility)
- Uses Conservative Q-Learning (CQL) to avoid overfitting
- Better long-term performance

**C) Online RL**
- Refines weights during live simulations
- Adapts to changing market conditions
- **Still respects no-future-data rule**

### 4. Live Simulation

The simulator processes data **tick-by-tick**:

```python
# Pseudocode of simulation loop
for each_new_candle in live_stream:
    # 1. Extract features (only using past candles)
    features = extract_features(past_candles_only)
    
    # 2. Make decision (model inference)
    action = model.decide(features)
    
    # 3. Execute trade (if confident enough)
    if action == BUY and confidence > threshold:
        execute_buy()
    
    # 4. Check exits (stop loss, take profit, rug)
    check_exits()
    
    # 5. Log everything
    log_decision(features, action, confidence, "why")
    
    # 6. Update model (online learning, optional)
    if online_learning_enabled:
        model.update(reward)
```

**KEY POINT:** The simulator NEVER sees future candles. It's identical to real trading.

### 5. Causality Validation

The system has **built-in verification**:

```python
# Every decision is checked
def validate_causality(decision_time, features_used):
    for feature in features_used:
        # Make sure feature timestamp < decision time
        if feature.timestamp >= decision_time:
            raise CausalityViolation("Future data leak detected!")
```

This prevents any accidental data leakage.

### 6. Evaluation

After simulation, generate reports with:
- **PnL trajectory** (equity curve over time)
- **Win rate** (% of profitable trades)
- **Sharpe ratio** (risk-adjusted returns)
- **Max drawdown** (worst peak-to-trough decline)
- **Trade logs** (every decision with reasons)
- **Confidence evolution** (model's certainty over time)

### 7. Explainability

For every trade, the system logs:
- **Top 3 contributing features** (why did it buy/sell?)
- **Confidence score** (how sure was it?)
- **Alternative actions considered**
- **Risk assessment at decision time**

Example log:
```
[2025-01-10 14:32:15] BUY ABC123...
Confidence: 0.87
Top Features:
  1. vol_pulse_15m = 2.3 (very high volume)
  2. buy_sell_ratio = 1.8 (strong buying)
  3. liq_growing = True (LP increasing)
Risk Assessment: LOW (all safety checks passed)
```

## 📊 Training & Testing

### Offline Training

```bash
# Train imitation model on 30 days of data
python scripts/train_offline.py \
    --model-type imitation \
    --days 30 \
    --test-split 0.2 \
    --save-as model_imitation_v1
```

This:
1. Loads Beta.2 data (oldest to newest)
2. Splits into train/test (chronological, not random!)
3. Trains model on train set
4. Evaluates on test set
5. Saves model if metrics are good

### Cross-Validation

```bash
# Test model on non-overlapping time windows
python scripts/evaluate_model.py \
    --model-id model_imitation_v1 \
    --cross-validate \
    --windows 5
```

This splits time into 5 windows and tests on each.

### Model Comparison

```bash
# Compare 3 models on same data
python scripts/compare_models.py \
    --models model_v1,model_v2,model_v3 \
    --days 7 \
    --metric sharpe_ratio
```

This generates a report showing which model performs best.

## 🛡️ Safety & Exit Logic

### Automatic Exits

The system exits positions when:
1. **Stop loss hit** (configurable %, e.g. -8%)
2. **Take profit hit** (configurable %, e.g. +20%)
3. **Liquidity drain** (LP drops > threshold)
4. **No fills** (N intervals without volume)
5. **Pool migration** (LP moves to new pool)
6. **Rug detected** (suspicious activity)

### Rug Detection

The system monitors:
- **LP drain speed** (rapid LP removal)
- **Deployer wallet** (selling large amounts)
- **Top holder movements** (whale dumping)
- **Honeypot signals** (can't sell)
- **Pool migration** (LP to new address)

If detected, the system:
1. Immediately exits position
2. Tags coin as "RUGGED"
3. Blacklists mint for 24h
4. Logs incident for analysis

### Revival Detection

Sometimes rugged coins recover. The system:
- Monitors blacklisted coins
- Tracks if LP returns
- Tags as "REVIVED" if stable again
- Can re-enter (with caution flag)

## 🎓 Example Workflow

### Scenario: Training and deploying a model

```bash
# Step 1: Import fresh Beta.2 data
python cli.py import_beta2 --path "C:\beta2\data" --days 30

# Step 2: Train imitation model
python scripts/train_offline.py \
    --model-type imitation \
    --days 30 \
    --min-trades 100 \
    --save-as model_jan_2025_v1

# Output:
# ✅ Training complete!
# Model: model_jan_2025_v1
# Train accuracy: 0.87
# Test accuracy: 0.83
# Trades: 247
# Win rate: 62.3%
# Sharpe: 1.45

# Step 3: Evaluate on holdout data
python scripts/evaluate_model.py \
    --model-id model_jan_2025_v1 \
    --days 7 \
    --bankroll 10000

# Output:
# ✅ Evaluation complete!
# PnL: $1,245.67 (12.46%)
# Win rate: 58.9%
# Sharpe: 1.32
# Max DD: 8.3%
# Trades: 34

# Step 4: Compare with baseline
python scripts/compare_models.py \
    --models baseline,model_jan_2025_v1 \
    --days 7

# Output:
# Model Comparison Results:
# ========================
# baseline:         PnL: $345.23  (3.45%)  Sharpe: 0.67
# model_jan_2025_v1: PnL: $1,245.67 (12.46%) Sharpe: 1.32
# Winner: model_jan_2025_v1 (+263% PnL improvement)

# Step 5: Deploy to live simulation
python scripts/simulate_live.py \
    --model-id model_jan_2025_v1 \
    --bankroll 10000 \
    --discord-webhook "YOUR_WEBHOOK_URL_HERE"  # REPLACE_ME

# Output:
# 🚀 Live simulation started!
# Model: model_jan_2025_v1
# Bankroll: $10,000
# Status: RUNNING
# Discord: Connected
# Press Ctrl+C to stop
```

## 🔧 Configuration

### Environment Variables (.env)

```bash
# Database
DB_HOST=localhost              # REPLACE_ME if not localhost
DB_PORT=5432
DB_NAME=beta31_ml
DB_USER=postgres               # REPLACE_ME
DB_PASSWORD=your_password      # REPLACE_ME

# Beta.2 Integration
BETA2_DATA_PATH=C:\beta2\data  # REPLACE_ME
BETA2_DB_PATH=C:\beta2\db      # REPLACE_ME (if using SQLite)

# Model Storage
MODEL_DIR=./models
CHECKPOINT_DIR=./checkpoints

# Training
DEFAULT_TRAIN_DAYS=30
DEFAULT_TEST_SPLIT=0.2
MIN_TRAIN_SAMPLES=100

# Simulation
LIVE_UPDATE_INTERVAL=5         # seconds
MAX_CONCURRENT_POSITIONS=5
DEFAULT_BANKROLL=10000

# Safety
MAX_POSITION_SIZE_PCT=0.10     # 10% of bankroll max
STOP_LOSS_PCT=0.08             # 8% stop loss
TAKE_PROFIT_PCT=0.20           # 20% take profit
MAX_DAILY_LOSS_PCT=0.15        # 15% max daily loss

# Rug Detection
LP_DRAIN_THRESHOLD_PCT=0.30    # 30% LP drain = rug
DEPLOYER_SELL_THRESHOLD_PCT=0.20  # 20% deployer sell = rug
HONEYPOT_TAX_THRESHOLD_PCT=0.10   # 10% tax = suspect

# Discord
DISCORD_WEBHOOK_URL=https://...  # REPLACE_ME (optional)
```

### Model Configuration (model_config.yaml)

```yaml
# Imitation Learning
imitation:
  algorithm: xgboost              # or random_forest
  max_depth: 6
  n_estimators: 100
  learning_rate: 0.1
  
# Offline RL
offline_rl:
  algorithm: cql                  # or bcq
  discount: 0.99
  tau: 0.005
  alpha: 0.2
  
# Online RL
online_rl:
  enabled: true
  learning_rate: 0.001
  update_frequency: 10            # updates per episode
  
# Ensemble
ensemble:
  enabled: false
  models: [model_v1, model_v2]
  weights: [0.6, 0.4]
```

## 📈 Performance Metrics

### Primary Metrics

1. **Net PnL** - Total profit/loss ($)
2. **PnL %** - Return on investment (%)
3. **Win Rate** - % of profitable trades
4. **Sharpe Ratio** - Risk-adjusted returns (higher = better)
5. **Max Drawdown** - Worst peak-to-trough decline (%)

### Secondary Metrics

6. **Sortino Ratio** - Downside risk-adjusted returns
7. **Profit Factor** - Gross profit / gross loss
8. **Avg Win** - Average winning trade ($)
9. **Avg Loss** - Average losing trade ($)
10. **Consistency** - % of profitable days

### Risk Metrics

11. **Volatility** - Standard deviation of returns
12. **Max Position** - Largest single position size
13. **Avg Exposure** - Average % of bankroll in positions
14. **Max Concurrent** - Most positions held simultaneously

## 🐛 Troubleshooting

### Database Connection Error
```
Error: could not connect to database
```
**Solution:** Check `.env` credentials and ensure PostgreSQL is running.

### No Beta.2 Data Found
```
Error: no coins found in Beta.2 data path
```
**Solution:** Check `BETA2_DATA_PATH` in `.env` and run Beta.2 first to generate data.

### Causality Violation Detected
```
CausalityViolation: Feature timestamp >= decision time
```
**Solution:** This is a safety check! It means the code tried to use future data. Check feature engineering logic.

### Model Training Failed
```
Error: insufficient training samples
```
**Solution:** Need more data. Run Beta.2 longer to collect more coin discoveries.

### Simulation Not Starting
```
Error: no live data feed available
```
**Solution:** Check data feed connection (DexScreener, Helius, etc.).

## 🎯 Next Steps

### After Setup:

1. **Run Beta.2** to collect coin data (at least 7-14 days)
2. **Import data** to Beta.3.1 database
3. **Train first model** on historical data
4. **Evaluate** on test set
5. **Paper trade** in live sim to verify causality
6. **Iterate** based on results

### Future Enhancements:

- Multi-agent ensemble (vote on decisions)
- Transfer learning from other DEXes
- Sentiment analysis integration
- Advanced rug prediction models
- Real-time strategy optimization

## 📚 Additional Resources

- `ARCHITECTURE.md` - Detailed system design
- `docs/feature_engineering.md` - Feature calculation details
- `docs/rl_implementation.md` - RL algorithm details
- `docs/causality.md` - Time-ordering validation
- `docs/api.md` - REST API documentation

## 🤝 Integration with Beta.2

Beta.3.1 reads Beta.2's data automatically. When Beta.2 discovers a coin:

1. Beta.2 stores: `{mint, timestamp, score, features, safety_results}`
2. Beta.3.1 ETL: Imports to database with proper time-indexing
3. Beta.3.1 Features: Derives additional ML features
4. Beta.3.1 Model: Makes live prediction (no future data)
5. Beta.3.1 Sim: Executes paper trade if confident
6. Beta.3.1 Logger: Records decision with "why"

## 📝 Important Notes

### What Makes This Different:

1. **True Live-Only**: Unlike backtesting that can "peek", this simulates exactly like real trading
2. **Verified Causality**: Built-in checks prevent any data leakage
3. **Continuous Learning**: Models update from every session
4. **Explainable**: Every decision is logged with reasons
5. **Safe**: Multiple layers of exit logic and rug protection

### Limitations:

- **Past performance ≠ future results** - ML models learn patterns but can't predict black swans
- **Data quality matters** - Bad data in = bad predictions out
- **Overfitting risk** - Always validate on holdout data
- **Market regime changes** - Models may need retraining as markets evolve

## 📜 License

Internal use only. Not for distribution.

---

**Built with ❤️ for intelligent memecoin trading**

**Remember:** This is paper trading by default. Test thoroughly before risking real money!

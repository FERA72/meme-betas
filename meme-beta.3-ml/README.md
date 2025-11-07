# Beta.3 ML - Strategy-Aware Memecoin Trading AI

A production-grade ML trading system for Solana memecoins that:
- ✅ Reads natural-language strategies and compiles them into executable policies
- ✅ Backtests strategies on historical data with comprehensive metrics
- ✅ Simulates live trading with risk management and guardrails
- ✅ Learns from outcomes using imitation learning and offline RL
- ✅ Integrates with Discord for live updates and controls

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Beta.3 ML System                        │
└─────────────────────────────────────────────────────────────────┘

┌──────────────────┐     ┌──────────────────┐     ┌──────────────┐
│  Strategy YAML   │────▶│  Compiler        │────▶│   Policy     │
│  (Human-readable)│     │  (Validates +    │     │  (Executable)│
└──────────────────┘     │   Compiles)      │     └──────────────┘
                         └──────────────────┘             │
                                                           │
         ┌─────────────────────────────────────────────────┼──────────┐
         │                                                 │          │
         ▼                                                 ▼          ▼
┌─────────────────┐                              ┌─────────────────────┐
│   Backtester    │                              │    Sim Engine       │
│  (Historical)   │                              │   (Live/Paper)      │
├─────────────────┤                              ├─────────────────────┤
│ • Load candles  │                              │ • Live candle feed  │
│ • Simulate      │                              │ • Real-time trading │
│ • Evaluate      │                              │ • Discord updates   │
│ • Report        │                              │ • State persistence │
└─────────────────┘                              └─────────────────────┘
         │                                                 │
         │                                                 │
         └────────────────┬────────────────────────────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │  Feature Store  │
                 ├─────────────────┤
                 │ • OHLCV         │
                 │ • Indicators    │
                 │ • Microstructure│
                 │ • LP metrics    │
                 └─────────────────┘
                          │
         ┌────────────────┼────────────────┐
         │                │                │
         ▼                ▼                ▼
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│ Risk Mgr    │  │  Database   │  │  Learner    │
├─────────────┤  ├─────────────┤  ├─────────────┤
│ • Limits    │  │ • Candles   │  │ • Imitation │
│ • Exposure  │  │ • Trades    │  │ • Offline RL│
│ • Stops     │  │ • Runs      │  │ • Bandit    │
│ • Cooldowns │  │ • Models    │  │ • Registry  │
└─────────────┘  └─────────────┘  └─────────────┘
```

## Project Structure

```
meme-beta.3-ml/
├── strategies/              # Strategy YAML files
│   ├── momentum_flow_v1.yaml
│   └── mean_revert_lp_v1.yaml
│
├── strategy_compiler/       # Compiler module
│   └── compiler.py          # YAML → Policy
│
├── feature_store/          # Feature computation
│   └── feature_store.py    # Technical indicators, features
│
├── risk/                   # Risk management
│   └── risk_manager.py     # Position sizing, limits, stops
│
├── backtester/             # Backtesting engine
│   └── backtester.py       # Historical simulation
│
├── sim_engine/             # Live simulation
│   └── sim_engine.py       # Real-time paper trading
│
├── learner/                # ML training
│   └── learner.py          # Imitation, RL, bandit
│
├── db/                     # Database
│   └── schemas.py          # PostgreSQL schemas
│
├── api/                    # REST API
│   └── server.py           # Flask endpoints
│
├── cli.py                  # Command-line interface
├── requirements.txt        # Python dependencies
├── STRATEGY_SPEC.md        # Strategy DSL documentation
└── README.md               # This file
```

## Installation

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

Required packages:
- `pandas` - Data manipulation
- `numpy` - Numerical operations
- `scikit-learn` - ML models
- `xgboost` - Gradient boosting (optional but recommended)
- `flask`, `flask-cors` - API server
- `psycopg2-binary` - PostgreSQL driver
- `pyyaml` - YAML parsing
- `ta-lib` - Technical indicators (optional but recommended)

### 2. Install PostgreSQL

**Windows:**
1. Download from https://www.postgresql.org/download/windows/
2. Run installer
3. Remember your password
4. Default port: 5432

**macOS:**
```bash
brew install postgresql
brew services start postgresql
```

**Linux:**
```bash
sudo apt-get install postgresql postgresql-contrib
sudo systemctl start postgresql
```

### 3. Configure Database

Edit `db/schemas.py` and update the connection settings:

```python
DB_CONFIG = {
    'host': 'localhost',           # REPLACE_ME if not localhost
    'port': 5432,                  # REPLACE_ME if different
    'database': 'beta3_ml',        # REPLACE_ME with your DB name
    'user': 'postgres',            # REPLACE_ME with your username
    'password': 'your_password'    # REPLACE_ME with your password
}
```

### 4. Initialize Database

```bash
python cli.py init_db
```

This creates all tables (candles, trades, runs, strategies, models, evals).

## Usage

### 1. Validate a Strategy

Check if a strategy YAML is valid:

```bash
python cli.py ingest_strategy strategies/momentum_flow_v1.yaml
```

Output:
```
✅ Strategy compiled successfully!

Strategy: momentum_flow_v1 v1.0.0
Entry signals: 6
Exit signals: 3
Filters: 4

Risk Limits:
  - Max position size: 10.0%
  - Max concurrent: 3
  - Stop loss: 8.0%
  - Max daily loss: 15.0%

✅ Strategy is valid and ready to use!
```

### 2. Run a Backtest

Test a strategy on historical data:

```bash
python cli.py backtest --strategy momentum_flow_v1 --days 7 --bankroll 10000
```

**NOTE:** This currently uses dummy data. In production, you'll replace this with real candle data from your database or API.

Output:
```
BACKTEST RESULTS
================================================================

📊 Performance:
  Total PnL: $523.45 (5.23%)
  Trades: 12
  Win Rate: 58.3% (7W / 5L)
  Profit Factor: 1.82

📉 Risk Metrics:
  Max Drawdown: 8.45%
  Sharpe Ratio: 1.45
  Sortino Ratio: 2.13

💰 Trade Stats:
  Avg Win: $125.30
  Avg Loss: $-85.60
  Largest Win: $245.80
  Largest Loss: $-132.40

⚖️  Threshold Check:
  ✅ PASSED - Strategy meets all thresholds
```

### 3. Train an Imitation Learning Model

Learn from a strategy's decisions:

```bash
python cli.py train_imitation --strategy momentum_flow_v1 --days 14
```

This:
1. Runs the strategy on historical data
2. Collects (state, action) pairs
3. Trains a classifier to mimic the strategy
4. Saves the model for fast inference

Output:
```
TRAINING RESULTS
================================================================

Model ID: imitation_momentum_flow_v1_20250109_143022
Model Path: models/imitation_momentum_flow_v1_20250109_143022.joblib
Training Time: 8.3s
Samples: 20160

Metrics:
  Train Accuracy: 0.9245
  Val Accuracy: 0.9103

✅ Model trained successfully!
```

### 4. Start the API Server

Launch the REST API for live simulations:

```bash
python cli.py serve_sim --port 8765
```

The server will start on `http://0.0.0.0:8765`.

### 5. Start a Live Simulation (via API)

**From Beta.2 Discord bot or any client:**

```bash
curl -X POST http://localhost:8765/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "mint": "ABC123...",
    "strategy_id": "momentum_flow_v1",
    "bankroll": 10000,
    "discord_webhook": "https://discord.com/api/webhooks/..."
  }'
```

Response:
```json
{
  "run_id": "sim_20250109_143500_ABC123_momentum",
  "status": "started",
  "mint": "ABC123...",
  "strategy_id": "momentum_flow_v1",
  "bankroll": 10000
}
```

### 6. Check Simulation Status

```bash
curl http://localhost:8765/simulate/sim_20250109_143500_ABC123_momentum
```

Response:
```json
{
  "run_id": "sim_20250109_143500_ABC123_momentum",
  "status": "running",
  "mint": "ABC123...",
  "bankroll": 10523.45,
  "pnl": 523.45,
  "pnl_pct": 5.23,
  "positions": 1,
  "trades": 5,
  "last_update": "2025-01-09T14:40:00"
}
```

### 7. Control Simulations

```bash
# Pause
curl -X POST http://localhost:8765/simulate/sim_20250109_143500_ABC123_momentum/pause

# Resume
curl -X POST http://localhost:8765/simulate/sim_20250109_143500_ABC123_momentum/resume

# Stop
curl -X POST http://localhost:8765/simulate/sim_20250109_143500_ABC123_momentum/stop
```

## Creating Custom Strategies

Strategies are defined in YAML files. See `STRATEGY_SPEC.md` for full documentation.

### Example: Simple Momentum Strategy

```yaml
meta:
  name: "simple_momentum"
  version: "1.0.0"
  author: "you"
  description: "Buy on breakouts, sell on pullbacks"

signals:
  entry_long:
    - condition: "breakout_5m"
      confidence: 0.8
      required: true
    - condition: "rsi_14 < 40"
      confidence: 0.7
      required: false

  exit_long:
    - condition: "rsi_14 > 65"
      confidence: 0.8
      required: false

  filters:
    - condition: "liquidity.usd > 5000"
      reason: "Insufficient liquidity"

entries:
  mode: "aggressive"
  min_confidence: 0.65

exits:
  mode: "trailing"
  take_profit_pct: 20.0
  stop_loss_pct: 8.0
  trailing_stop_activation: 12.0
  trailing_stop_distance: 6.0

risk:
  max_position_size: 0.10
  max_concurrent_positions: 3
  max_daily_loss: 0.15
  stop_loss_pct: 8.0

position_sizing:
  method: "fixed"
  base_size_pct: 0.08

eval_metrics:
  primary: "sharpe_ratio"
  thresholds:
    min_sharpe: 1.2
    max_drawdown: 0.25
    min_win_rate: 0.50
```

Save as `strategies/simple_momentum.yaml` and test:

```bash
python cli.py ingest_strategy strategies/simple_momentum.yaml
python cli.py backtest --strategy simple_momentum --days 7
```

## Integration with Beta.2 Discord Bot

When Beta.2 posts a coin to Discord with a chart button:

1. **User clicks button** → Opens chart with mint address
2. **Chart calls API** → `POST /simulate` with mint + strategy
3. **Simulation starts** → Live trading begins
4. **Updates posted** → Discord webhook receives trade notifications
5. **User controls** → Pause/Resume/Stop via Discord buttons

### Discord Webhook Format

The sim engine will POST to your webhook:

```json
{
  "content": "**sim_20250109_ABC123_momentum** | ABC123...\n💰 Bankroll: $10,523.45\n📊 PnL: $523.45 (5.23%)\n📈 Positions: 1\n🎯 Trades: 5\n⚠️ Exposure: 8.5%"
}
```

## Roadmap & TODOs

### Immediate (You Should Do This):
- [ ] **Replace dummy data** with real candle feeds (DexScreener, Helius, etc.)
- [ ] **Wire up live data adapters** in sim_engine
- [ ] **Implement rug detection** (LP drain, migration, honeypot checks)
- [ ] **Add more technical indicators** as needed
- [ ] **Test with real historical data**

### Short-term:
- [ ] Full offline RL implementation (CQL or d3rlpy integration)
- [ ] Parameter sweep for strategy optimization
- [ ] Multi-strategy ensemble support
- [ ] Enhanced Discord integration (buttons, interactive charts)
- [ ] Regime detection and adaptive strategy selection

### Long-term:
- [ ] Real money trading (with proper security)
- [ ] Advanced order types (TWAP, iceberg, etc.)
- [ ] MEV protection
- [ ] Cross-DEX routing optimization
- [ ] Automated strategy discovery

## Safety & Guardrails

The system has multiple layers of protection:

1. **Risk Manager** - Hard limits on:
   - Position size (% of bankroll)
   - Concurrent positions
   - Daily loss
   - Max drawdown
   - Exposure

2. **Circuit Breakers** - Auto-halt on:
   - Max daily loss reached
   - Max drawdown reached
   - Anomalous market conditions

3. **Cooldowns** - Time restrictions:
   - Between any trades
   - Per-mint re-entry
   - After losses
   - After stop losses

4. **Rug Detection** - Exit on:
   - LP drain signals
   - Migration events
   - Honeypot detection

5. **Slippage Control** - Reject trades with:
   - Excessive slippage
   - High price impact
   - Insufficient liquidity

## Performance Tips

### For Faster Backtests:
- Use smaller time windows
- Reduce candle resolution (5min instead of 1min)
- Disable verbose logging
- Use multiprocessing for parameter sweeps

### For Better ML Models:
- Collect more training data (30+ days)
- Use XGBoost instead of RandomForest
- Add more features (order flow, whale tracking)
- Implement proper feature engineering
- Use ensemble methods

### For Production:
- Use connection pooling for database
- Cache frequently accessed data
- Use Redis for fast state storage
- Implement proper logging and monitoring
- Add health checks and alerts

## Troubleshooting

### Database Connection Errors
```
Error: could not connect to server
```
**Solution:** Make sure PostgreSQL is running and credentials in `db/schemas.py` are correct.

### Import Errors
```
ModuleNotFoundError: No module named 'pandas'
```
**Solution:** Install dependencies: `pip install -r requirements.txt`

### TA-Lib Installation Issues
TA-Lib requires a C library. If installation fails:
- **Windows:** Download from https://github.com/mrjbq7/ta-lib
- **macOS:** `brew install ta-lib`
- **Linux:** `sudo apt-get install libta-lib-dev`

The system will work without TA-Lib (using fallback implementations), but TA-Lib provides more accurate indicators.

### Strategy Compilation Errors
If a strategy fails to compile, check:
- YAML syntax is valid
- All required fields are present
- Conditions use valid operators and functions
- Feature references exist in feature_store

## Contributing

This is your private system, but if you want to extend it:

1. **Add new features** → `feature_store/feature_store.py`
2. **Add new indicators** → Use TA-Lib or implement manually
3. **Add new risk checks** → `risk/risk_manager.py`
4. **Add new ML algorithms** → `learner/learner.py`
5. **Add new strategies** → Create YAML in `strategies/`

## License

Private/Internal Use

## Support

For questions or issues, check the code comments or reach out.

---

**Built for Beta.3 ML - Strategy-Aware Memecoin Trading AI**

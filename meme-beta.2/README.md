# 🚀 MEME TOKEN SCANNER - BETA 2.0

**This makes beta.1 look like amateur hour!**

## 🔥 NEW IN BETA 2.0

### Professional-Grade Features:
✅ **TTL Cache** - Smart deduplication prevents spam  
✅ **Rate Limiter** - Exponential backoff protects APIs  
✅ **Comprehensive Safety Gates** - LP lock, authorities, honeypot detection  
✅ **Regime-Aware Scoring** - FRESH vs YOUNG with logistic curves (no more linear cliffs!)  
✅ **Winner-Finder Mode** - Detects 10x-100x potential gems  
✅ **Risk Penalty System** - Sophisticated risk assessment  
✅ **ML-Ready Logging** - All features saved for training  
✅ **Multi-Pool Siphon Detection** - Catches liquidity rugs  

### Scoring Improvements:
- **Logistic curves** prevent over-rewarding outliers
- **Volume Pulse** metric (15m vol / liquidity)
- **Buy/Sell Ratio** quality assessment  
- **FDV/Liq** bubble detection
- **Dynamic thresholds** based on token age

### Safety Gates:
- LP lock verification (95%+ required)
- Mint/Freeze authority checks
- Honeypot simulation (max 10% tax)
- Deployer activity monitoring
- Top holder concentration limits

## 📦 INSTALLATION

### 1. Setup Virtual Environment
```bash
# Create virtual environment
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
```bash
# Copy the example file
cp .env.example .env

# Edit .env and add your keys:
# - HELIUS_API_KEY (get from helius.dev)
# - DISCORD_WEBHOOK_URL (create webhook in Discord server settings)
```

## 🎯 USAGE

### Run the Bot
```bash
python runner.py
```

### Configuration
Edit `core/config.py` to customize:
- Score thresholds
- Age limits  
- Safety gate strictness
- Winner-finder criteria
- Rate limits

## 📊 HOW IT WORKS

### 1. Discovery Pipeline
```
Raydium Transactions → Extract Mints → Fetch Market Data
```

### 2. Safety Checks
```
LP Lock → Authorities → Honeypot → Deployer → Multi-Pool
```

### 3. Scoring System
```
Features Extraction → Regime Detection → Calculate Score → Apply Penalties
```

### 4. Winner Detection
```
Safety Gates → Age/Liq/VolPulse → Authorities → Distribution → Upgrade Signals
```

## 🎨 SCORE BREAKDOWN

### FRESH Regime (0-12 minutes)
- **35%** Volume Pulse (vol/liq intensity)
- **25%** Liquidity (safety cushion)
- **20%** Buy/Sell Ratio (buyer quality)
- **10%** FDV/Liq (valuation health)
- **10%** Holder Growth (distribution)

### YOUNG Regime (12-30 minutes)
- **30%** Vol/Liq 24h (sustained demand)
- **25%** Liquidity (safety)
- **15%** Buy/Sell Ratio (quality)
- **15%** Holder Growth 60m (trend)
- **15%** FDV/Liq (valuation)

### Risk Penalties
- Mint/Freeze Active: **-30 each**
- Deployer Selling: **-20**
- Top5 Concentration: **-10**
- Multi-Pool: **-10**
- High Tax: **-30**
- FDV Bubble: **-10**

## 🏆 WINNER-FINDER MODE

Detects 10x-100x potential with strict criteria:
- Age ≤ 20 minutes
- Liquidity ≥ $2k (allows thin for early entry)
- Volume Pulse ≥ 1.5x liquidity
- FDV/Liq between 10-80
- Authorities revoked
- Deployer neutral
- Top5 ≤ 45%
- Single pool only

**Upgrade Signals:**
- 💰 Strong Buy Pressure (ratio ≥ 1.7)
- 🌊 Extreme Volume (pulse ≥ 2.0)
- 📈 Strong Momentum (5m gain > 20%)

## 📈 IMPROVEMENTS OVER BETA.1

| Feature | Beta 1 | Beta 2 |
|---------|--------|--------|
| Scoring | Linear (bad) | Logistic curves (smooth) |
| Safety Gates | Basic | Comprehensive (6 checks) |
| Caching | Simple dict | TTL cache with smart logic |
| Rate Limiting | Basic semaphore | Exponential backoff |
| Winner Detection | ❌ None | ✅ Full system |
| Risk Assessment | Simple flags | Penalty system |
| ML Readiness | ❌ No | ✅ JSONL logging |
| Feature Extraction | 10 metrics | 25+ metrics |

## 🔧 ADVANCED CONFIG

### Adjust Safety Strictness
```python
# core/config.py
SAFETY_MIN_LP_LOCKED_PCT = 95  # Lower = more risky tokens
SAFETY_REQUIRE_MINT_REVOKED = True  # False = allow mint auth
SAFETY_MAX_HONEYPOT_TAX = 10  # Higher = allow more tax
```

### Tune Score Thresholds
```python
MIN_SCORE_FRESH = 40  # Lower = more tokens
MIN_SCORE_YOUNG = 45  # Raise to be more selective
```

### Winner-Finder Settings
```python
WINNER_MODE_ENABLED = True
WINNER_MIN_LIQ = 2000  # Minimum $2k
WINNER_MIN_VOLPULSE = 1.5  # 1.5x liquidity volume
```

## 📝 NOTES

- All safety checks have PLACEHOLDER implementations
- In production, implement actual:
  - LP lock verification via RPC
  - Authority checks via token account parsing
  - Honeypot simulation via Jupiter API
  - Deployer tracking via Helius transactions
  - Holder distribution via DAS API

## 🤝 CREDITS

Built for professional meme token discovery.  
Beta 2.0 represents a MASSIVE upgrade over beta.1.

**Key Improvements:**
- Logistic scoring curves (no more cliffs!)
- Comprehensive safety system
- Winner-finder for gems
- ML-ready infrastructure
- Professional caching & rate limiting

---

**Made with 🔥 by someone who knows beta.1 was just a warmup**

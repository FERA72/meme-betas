# 🚀 MEME-BETA.1 - ADVANCED BOT UPGRADE

## 🎯 Major Improvements Over Beta

### 1. ⚡ Detection Pipeline (Faster)
- **10-second polling** instead of 20s (50% faster)
- **Async I/O** with aiohttp for concurrent API calls
- **Aggressive de-duplication** with TTL cache (10-15 min)
- **Rate limiting** with backpressure (max 12 concurrent requests)
- **Exponential backoff** on 429 errors

### 2. 🧠 Regime-Aware Scoring
Two different scoring algorithms based on token age:

**FRESH Regime (≤ 12 minutes old):**
```
Score = 35% VolPulse + 25% Liq + 20% BuySell + 10% FDV/Liq + 10% HolderΔ
Min Score: 40
```

**YOUNG Regime (12-30 minutes old):**
```
Score = 30% Vol24h/Liq + 25% Liq + 15% BuySell + 15% HolderΔ + 15% FDV/Liq  
Min Score: 45
```

### 3. 📊 New Features (High Impact)

**VolPulse (15m):**
- `vol_15m_usd / liq_usd`
- Target range: 1.0 - 2.5 for fresh plays
- Higher = more trading activity relative to liquidity

**Buy/Sell Ratio:**
- Tracks both transaction counts and unique wallets
- `(buys / sells) AND (unique_buyers / unique_sellers)`
- Capped at 3.0 to avoid outliers
- Higher = more buy pressure

**Holder Growth:**
- `holders_now - holders_15m_ago`
- Penalizes flat or negative growth
- Positive growth = increasing interest

**Top-5 Concentration:**
- Sum of top 5 holder percentages
- Penalty if > 40% (whale risk)

**Deployer Netflow:**
- Tracks if deployer is selling
- Hard penalty if deployer sold > 1% in last 10-30 min

### 4. 🛡️ Safety Gates (Rug Protection)

**Mint/Freeze Authority Checks:**
- Auto-skip if mint authority is active
- Auto-skip if freeze authority is active
- Prevents rugs where dev can mint more or freeze trading

**LP Status:**
- Tags: Locked, Burned, or Unlocked
- Shows in Discord as risk flag

**Honey Pot Detection** (optional):
- Simulates tiny swap (0.001 SOL)
- Skips if sell fails or tax > 10%

**Deployer Behavior:**
- Flags if deployer sold > 0.5-1% early
- -20 score penalty or auto-skip

### 5. 🎨 Enhanced Discord UI

**Risk Flags Row:**
```
🚨 Risk: LP: Unlocked | MintAuth: Active | Deployer: Net Sell
```

**Volume Badges:**
```
📊 15m Vol: 1.3× Liq | Buy/Sell: 2.1× | Buyers: 45
```

**Better Color Coding:**
- 🟢 Green (70+) = Excellent
- 🟡 Gold (60-69) = Very Good
- 🟠 Orange (50-59) = Good
- 🔴 Red (40-49) = Passed but caution

**Buttons** (future):
- Live Chart
- Axiom
- DexScreener
- Add to Watchlist

### 6. 🗄️ Database Upgrades

**Normalized Schema:**
```sql
tokens(mint, symbol, decimals, first_seen_at, ...)
pairs(pair, mint, dex, pool_addr, ...)
signals(id, pair, t, features_json, score, regime, risk_flags, ...)
posts(signal_id, t, score, cooldown_until)
outcomes(signal_id, t_eval, ret_5m, ret_15m, ret_60m, max_dd, max_runup)
```

**Key Improvements:**
- Stores `features_json` for reproducibility
- `regime` field (fresh/young) for analysis
- `risk_flags` JSON for all safety checks
- Proper indexes for fast queries
- Cooldown tracking per mint

### 7. 📈 Analytics That Learn

**Bucketed Hit Rates:**
- By VolPulse bins (0-1×, 1-2×, 2-3×, 3×+)
- By FDV/Liq bins (<100, 100-200, 200-300, 300+)
- By Liquidity bins (<5k, 5-15k, 15-50k, 50k+)
- By Risk flags present/absent

**Calibration Curve:**
- Score deciles vs actual returns
- Reweight features based on performance

**Dead Liquidity Filter:**
- Compare outcomes where 24h vol < liq vs ≥ liq
- Auto-adjust thresholds

**Drift Monitor:**
- Rolling 7-day win rate
- Alerts when market regime changes (cold/hot)

### 8. ⚙️ Performance Improvements

**Async Architecture:**
- Non-blocking I/O for all API calls
- Bounded semaphores for rate limiting
- Circuit breakers on consecutive failures

**Smart Caching:**
- 10-15 min TTL cache for (mint, pair) lookups
- Prevents redundant DexScreener calls
- Cache hit rate tracking

**Observability:**
- Latency tracking (tx → post)
- API error rate monitoring
- Cache hit rate logging
- Per-regime success rate

### 9. 🎯 Smart Posting Rules

**Hysteresis:**
- Repost only if Δscore ≥ +8 (not +10)
- OR if new risk flags cleared
- OR if regime changed (fresh → young)

**Per-Mint Cooldown:**
- 8-minute cooldown between posts for same mint
- Prevents spam when token appears in many txs
- Cooldown stored in database

**Anti-Spam:**
- Max 3 posts per tick
- Prioritize highest scores
- Skip if posted within cooldown period

### 10. 🔧 Operational Improvements

**Circuit Breakers:**
- Pause DexScreener if 3+ consecutive 429s
- Resume after 30s sleep
- Prevents API ban

**Error Handling:**
- Graceful degradation on API failures
- Retry logic with exponential backoff
- Never crash on bad data

**Logging:**
- Structured JSON logs
- Separate files for errors/signals/outcomes
- Rotation and compression

---

## 📊 Scoring Formulas

### Fresh Regime (≤ 12 min)
```python
def score_fresh(features):
    vol_pulse = features['vol_15m'] / max(features['liq'], 1)
    buy_sell = min(features['buys'] / max(features['sells'], 1), 3.0)
    
    points_volpulse = 35 * logistic(vol_pulse, mid=1.5, k=2.0)
    points_liq = 25 * logistic(features['liq'], mid=15000, k=0.0001)
    points_buysell = 20 * logistic(buy_sell, mid=1.5, k=1.5)
    points_fdvliq = 10 * logistic(200 - features['fdv_liq'], mid=100, k=0.03)
    points_holders = 10 * logistic(features['holder_delta'], mid=10, k=0.2)
    
    return points_volpulse + points_liq + points_buysell + points_fdvliq + points_holders
```

### Young Regime (12-30 min)
```python
def score_young(features):
    vol_liq_ratio = features['vol_24h'] / max(features['liq'], 1)
    buy_sell = min(features['buys'] / max(features['sells'], 1), 3.0)
    
    points_volliq = 30 * logistic(vol_liq_ratio, mid=2.0, k=1.0)
    points_liq = 25 * logistic(features['liq'], mid=20000, k=0.00008)
    points_buysell = 15 * logistic(buy_sell, mid=1.3, k=1.2)
    points_holders = 15 * logistic(features['holder_delta'], mid=15, k=0.15)
    points_fdvliq = 15 * logistic(200 - features['fdv_liq'], mid=120, k=0.025)
    
    return points_volliq + points_liq + points_buysell + points_holders + points_fdvliq
```

### Logistic Transform
```python
import math

def logistic(x, mid, k):
    """Smooth S-curve to avoid linear cliffs"""
    return 1.0 / (1.0 + math.exp(-k * (x - mid)))
```

---

## 🚀 What You Get

**Faster Detection:**
- 10s polling vs 20s (50% faster)
- Async concurrent requests
- Smart caching and deduplication

**Better Quality:**
- Regime-aware scoring tuned for token age
- 8 new features vs 4 old features
- Safety gates catch rugs before you see them

**Smarter Filtering:**
- VolPulse catches momentum early
- Buy/Sell ratio confirms real demand
- Holder growth shows sustained interest
- Risk flags warn of danger

**Less Noise:**
- 8-minute cooldown per mint
- Hysteresis prevents score jitter
- Only repost on significant changes

**Learn & Improve:**
- Full feature storage for analysis
- Bucketed analytics show what works
- Drift detection adapts to market

---

## 📋 Migration Path

**Option 1: Side-by-Side (Recommended)**
- Keep beta running
- Run beta.1 alongside
- Compare results for 24-48 hours
- Switch when confident

**Option 2: Direct Upgrade**
- Stop beta
- Start beta.1
- Monitor closely first hour

**Your data is safe:**
- Beta.1 uses separate database
- No impact on beta database
- Can run both simultaneously

---

## 🎯 Quick Start

```powershell
cd C:\Users\k\projects\meme-beta.1
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt

# Test
python -m scripts.test_post

# Run
python .\runner.py
```

---

## 🔬 Testing Regime Scoring

The bot automatically determines regime based on age:
- **Fresh** (0-12 min): Optimized for catching early momentum
- **Young** (12-30 min): Optimized for sustained growth

You'll see in console:
```
[POSTED] WOOF score=72 regime=FRESH volpulse=1.8× buysell=2.3× (sid=1)
```

---

**This is a major upgrade. Once files are created, test side-by-side with beta for best results!**

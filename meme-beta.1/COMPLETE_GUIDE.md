# 🎓 COMPLETE GUIDE - MEME-BETA.1

## 📚 Table of Contents
1. [What is This?](#what-is-this)
2. [Installation](#installation)
3. [How It Works](#how-it-works)
4. [Configuration](#configuration)
5. [Running the Bot](#running-the-bot)
6. [Understanding the Output](#understanding-the-output)
7. [Analytics](#analytics)
8. [Troubleshooting](#troubleshooting)
9. [Advanced Tips](#advanced-tips)

---

## What is This?

**FreshBot Advanced v2.0** is a Solana memecoin detection bot that:
- Monitors Raydium DEX for new token launches
- Uses regime-aware scoring (different algorithms for fresh vs young tokens)
- Has 12+ features including VolPulse, Buy/Sell ratios, holder growth
- Includes safety gates to avoid rugs
- Posts high-quality signals to Discord
- Tracks outcomes for learning

**Key Innovation: Regime-Aware Scoring**
- Tokens ≤12 min old use "FRESH" algorithm (optimized for early momentum)
- Tokens 12-30 min old use "YOUNG" algorithm (optimized for sustained growth)

---

## Installation

### Step 1: Setup Environment
```powershell
cd C:\Users\k\projects\meme-beta.1
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
```

### Step 2: Configure .env
Your `.env` is already configured with your keys. Just verify:
```env
HELIUS_API_KEY=956fff6b-12d4-4685-9683-9a7fc0150f75
DISCORD_WEBHOOK=https://discord.com/api/webhooks/...
DRY_RUN=0
```

### Step 3: Test
```powershell
python -m scripts.test_post
```

Check Discord - you should see a test message!

---

## How It Works

### The Pipeline

```
1. Poll Helius RPC (every 10 seconds)
   ↓
2. Get 100 recent Raydium transactions
   ↓
3. Extract token mints from each transaction
   ↓
4. For each mint:
   ├─ Fetch market data from DexScreener (async, cached)
   ├─ Calculate effective age (min of tx age and pair age)
   ├─ Determine regime (FRESH ≤12m or YOUNG 12-30m)
   ├─ Run safety checks (mint auth, freeze auth, deployer, etc.)
   ├─ Calculate regime-specific score (0-100)
   ├─ Check if score meets threshold
   ├─ Check cooldown (8 min between posts for same mint)
   └─ If all pass → Post to Discord + Save to database
```

### Regime-Aware Scoring

**FRESH (≤ 12 minutes):**
Optimized for catching early momentum.
```
Score = 35% VolPulse      (15m volume vs liquidity)
      + 25% Liquidity     (Pool size)
      + 20% Buy/Sell      (Buyer pressure)
      + 10% Safety        (FDV/Liq ratio)
      + 10% Holder Growth (New holders)
```

**YOUNG (12-30 minutes):**
Optimized for sustained growth.
```
Score = 30% Vol24h/Liq    (Sustained volume)
      + 25% Liquidity     (Pool stability)
      + 15% Buy/Sell      (Continued pressure)
      + 15% Holder Growth (Growing interest)
      + 15% Safety        (Risk check)
```

---

## Configuration

See `.env` file for all settings. Key ones:

**Regime Boundaries:**
```env
FRESH_MAX_AGE=12         # FRESH regime up to 12 min
YOUNG_MAX_AGE=30         # YOUNG regime 12-30 min
```

**Score Thresholds:**
```env
MIN_SCORE_FRESH=40       # Min score for FRESH tokens
MIN_SCORE_YOUNG=45       # Min score for YOUNG tokens
SCORE_REPOST_BUMP=8      # Score improvement needed to repost
```

**Safety Gates:**
```env
SKIP_MINT_AUTHORITY=1          # Auto-reject if mint auth active
SKIP_FREEZE_AUTHORITY=1        # Auto-reject if freeze auth active
FDV_LIQ_MAX=300                # Max FDV/Liq ratio
```

---

## Running the Bot

### Easiest Way
```powershell
.\start.ps1
```

### Manual Way
```powershell
.\.venv\Scripts\Activate
python .\runner.py
```

### What You'll See

**Startup:**
```
================================================================================
🚀 ADVANCED MEMEBOT v2.0
================================================================================
DRY_RUN: False
Poll Interval: 10s
Fresh Regime: ≤12m (min score: 40)
Young Regime: 12-30m (min score: 45)
Cooldown: 8m between reposts
Safety: SKIP mint auth, SKIP freeze auth
================================================================================
```

**Operation:**
```
[Tick] Got 100 Raydium signatures

  ✗ ABC rejected: LOW_LIQ_$800
  ✗ XYZ score 38 < 40 (FRESH)
  ✅ POSTED: WOOF score=72 regime=FRESH risk=15 (sid=1)
  
[Summary] Checked 12 mints, posted 1
```

---

## Understanding the Output

### Discord Message Format

```
🚀 WOOF
Score: 72/100 🔥 FRESH

⏰ Age: 2.5m old
💰 Liquidity: $25,400
📊 Market Cap: $450,000

📈 Metrics
VolPulse: 1.50× Liq
Buy/Sell: 2.50×
Txns (15m): 45B / 18S

🎯 FRESH Score Breakdown
VolPulse:  28.5/35
Liquidity: 22.3/25
Buy/Sell:  16.8/20
Safety:    8.2/10
Holders:   6.5/10

🛡️ Risk Assessment
✅ LP Locked

🔗 Quick Links
📊 Axiom • 🦎 DexScreener

FreshBot v2 • FRESH Regime • Risk: 15/100
```

**Regime Indicators:**
- 🔥 = FRESH (≤12 min)
- ⭐ = YOUNG (12-30 min)

**Risk Flags:**
- ✅ LP Locked/Burned = Good
- ⚠️ LP Unlocked = Caution
- 🔴 Mint/Freeze Auth = Danger
- ⚠️ Deployer Sell = Caution

---

## Analytics

### Update Outcomes
```powershell
python -m scripts.update_outcomes
```

Calculates returns at 5m, 15m, 60m, 4h, 24h for all recent signals.

### View Performance
```powershell
python -m scripts.analytics
```

Shows:
- Win rates by regime
- Score calibration
- Recent signals with returns

**Example:**
```
📊 REGIME PERFORMANCE (Last 7 Days)

FRESH Regime:
  Win Rate (60m > 10%): 42.5%
  Average Score: 65.3
  Sample Size: 28 signals

YOUNG Regime:
  Win Rate (60m > 10%): 38.2%
  Average Score: 62.1
  Sample Size: 22 signals
```

---

## Troubleshooting

### Not Posting to Discord

**Check DRY_RUN:**
```powershell
notepad .env
# Make sure: DRY_RUN=0
```

**Test webhook:**
```powershell
python -m scripts.test_post
```

### Too Few Posts

**Lower thresholds in .env:**
```env
MIN_SCORE_FRESH=35
MIN_SCORE_YOUNG=40
MAX_AGE_MIN=40
```

### Too Many Posts

**Raise thresholds:**
```env
MIN_SCORE_FRESH=50
MIN_SCORE_YOUNG=55
MINT_REPOST_COOLDOWN=12
```

### Database Reset
```powershell
Remove-Item freshbot_advanced.sqlite3
python .\runner.py
```

---

## Advanced Tips

### Optimize for Earliest Catches
```env
FRESH_MAX_AGE=8
MIN_SCORE_FRESH=35
MIN_LIQ_USD_BASE=1500
POLL_SECONDS=8
```

### Optimize for Safety
```env
MIN_SCORE_FRESH=50
MIN_SCORE_YOUNG=55
SKIP_MINT_AUTHORITY=1
SKIP_FREEZE_AUTHORITY=1
FDV_LIQ_MAX=200
```

### Side-by-Side Testing

Run both bots and compare:
```powershell
# Terminal 1: Old bot
cd C:\Users\k\projects\meme-beta
python .\runner.py

# Terminal 2: New bot
cd C:\Users\k\projects\meme-beta.1
python .\runner.py
```

After 24 hours, compare:
- Which found better signals?
- Which had fewer false positives?
- Which regime performs better?

### Learn From Data

Daily routine:
```powershell
# 1. Update outcomes
python -m scripts.update_outcomes

# 2. Check analytics
python -m scripts.analytics

# 3. Adjust .env based on what works
notepad .env
```

Look for patterns:
- If FRESH wins more → Lower MIN_SCORE_FRESH
- If YOUNG wins more → Focus on YOUNG regime
- If high scores win → Raise minimum scores
- If low liquidity wins → Lower MIN_LIQ_USD_BASE

---

## 🎯 Quick Reference

### File Locations
```
C:\Users\k\projects\meme-beta.1\
├── .env                  ← Your configuration
├── runner.py             ← Main bot
├── start.ps1             ← Easy launcher
├── freshbot_advanced.sqlite3  ← Database
├── README.md             ← Quick start
├── COMPLETE_GUIDE.md     ← This file
├── UPGRADE_GUIDE.md      ← Full feature list
└── COMPARISON.md         ← Beta vs Beta.1
```

### Common Commands
```powershell
# Start bot
.\start.ps1

# Test Discord
python -m scripts.test_post

# Update outcomes
python -m scripts.update_outcomes

# View analytics
python -m scripts.analytics

# Edit config
notepad .env
```

### Important Settings
```env
DRY_RUN=0                # 0=post, 1=test
MIN_SCORE_FRESH=40       # FRESH threshold
MIN_SCORE_YOUNG=45       # YOUNG threshold
POLL_SECONDS=10          # Check interval
MINT_REPOST_COOLDOWN=8   # Repost cooldown
```

---

## 🚀 You're Ready!

1. Make sure `.env` has your API keys
2. Run: `.\start.ps1`
3. Watch Discord for signals
4. Update outcomes daily
5. Adjust settings based on results

**The bot will automatically:**
- Find new tokens fast (10s polling)
- Score them intelligently (regime-aware)
- Filter out rugs (safety gates)
- Post high-quality signals
- Track performance for learning

---

**For questions, check:**
- README.md (quick start)
- UPGRADE_GUIDE.md (all features)
- COMPARISON.md (vs old bot)
- This file (complete guide)

Good luck! 🎯

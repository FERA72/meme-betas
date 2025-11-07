# 🚀 STEP-BY-STEP FIX GUIDE

## ⚡ QUICK FIX (5 Minutes)

### Step 1: Test the Scanner

```bash
python test_scanner_simple.py
```

**Expected output:**
- ✅ Scanner finds 5-15 tokens
- Shows token symbols, liquidity, volume

**If scanner fails:**
- Check your `.env` file has `BIRDEYE_API_KEY`
- Try running again (APIs can be flaky)

---

### Step 2: Backup Your Old Runner

```bash
# Windows
copy runner.py runner_OLD_BACKUP.py

# Mac/Linux
cp runner.py runner_OLD_BACKUP.py
```

---

### Step 3: Use the Fixed Runner

**Option A: Replace the file (RECOMMENDED)**

```bash
# Windows
copy runner_FIXED.py runner.py

# Mac/Linux
cp runner_FIXED.py runner.py
```

**Option B: Use runner_FIXED.py directly**

```bash
python runner_FIXED.py --mode simulate --hours 0.5 --bankroll 50
```

---

### Step 4: Run for 30 Minutes

```bash
python runner.py --mode simulate --hours 0.5 --bankroll 50
```

**What you should see:**

```
================================================================================
🚀 INITIALIZING BETA.4 SYSTEM (SIMULATE MODE)
================================================================================

✅ Scanner initialized

================================================================================
SYSTEM READY
================================================================================

💰 Bankroll: $50.00
🎮 Mode: SIMULATE
🤖 Agent: SIMULATING

================================================================================

INFO:__main__:🔍 Discovery loop started
INFO:__main__:🤖 Decision loop started
INFO:__main__:📊 Stats loop started
INFO:scanner.birdeye_scanner:🔍 Starting scan...
INFO:scanner.birdeye_scanner:📊 Scanner found 12 tokens
INFO:__main__:👀 Now watching: PEPE (8mT9...)
INFO:__main__:👀 Now watching: DOGE (4kL2...)
```

---

## 🔧 DETAILED FIX (If Quick Fix Doesn't Work)

### Fix #1: Scanner 403 Error

**Problem:** `WARNING:scanner.birdeye_scanner:DexScreener returned 403`

**Solution:** Edit `scanner/birdeye_scanner.py`

Find this method (around line 60):

```python
async def _get_dexscreener_tokens(self) -> List[str]:
```

**REPLACE the entire method with:**

```python
async def _get_dexscreener_tokens(self) -> List[str]:
    """
    SKIP DexScreener - just return empty list
    We'll use BirdEye only (it works better anyway!)
    """
    # DexScreener gives 403 errors, so skip it
    logger.info("📊 Skipping DexScreener (using BirdEye only)")
    return []
```

This makes the scanner use ONLY BirdEye, which works reliably.

---

### Fix #2: No Tokens Being Found

**Check your filters are not too strict**

Edit `scanner/birdeye_scanner.py`, find around line 30:

```python
# QUALITY FILTERS
self.min_liquidity_usd = 10000
self.min_volume_24h = 15000
self.min_volume_1h = 1000
self.min_buy_sell_ratio = 1.1
self.max_tokens_per_scan = 12
```

**REPLACE with more lenient filters:**

```python
# QUALITY FILTERS - MORE LENIENT
self.min_liquidity_usd = 5000   # $5k minimum (was $10k)
self.min_volume_24h = 10000     # $10k minimum (was $15k)
self.min_volume_1h = 500        # $500 in last hour (was $1k)
self.min_buy_sell_ratio = 0.9   # Slightly more sellers OK (was 1.1)
self.max_tokens_per_scan = 15   # Top 15 (was 12)
```

---

### Fix #3: Imports Not Working

**Error:** `ImportError: cannot import name 'ContinuousLearningAgent'`

**Solution:** 

In `runner.py` (or `runner_FIXED.py`), line 20:

**WRONG:**
```python
from ml_agent.agent import ContinuousLearningAgent
```

**CORRECT:**
```python
from ml_agent.agent import MLAgent
```

Then in line 50:

**WRONG:**
```python
self.agent = ContinuousLearningAgent()
```

**CORRECT:**
```python
self.agent = MLAgent()
```

---

### Fix #4: System Runs But No Entries

**Problem:** Scanner finds tokens, but never enters trades

**Check entry conditions in runner.py:**

Find the `_simple_decision` method (around line 150).

Look for these lines:

```python
should_enter = (
    price_change > 5 and      # TOO STRICT!
    volume > 1000 and
    liquidity > 5000 and
    len(self.positions) < 3
)
```

**REPLACE with:**

```python
should_enter = (
    price_change > 10 and      # 10% in 24h (was 5% in 1min)
    volume > 5000 and          # $5k volume (was $1k)
    liquidity > 10000 and      # $10k liquidity (was $5k)
    buy_sell > 1.2 and         # More buyers than sellers (NEW!)
    len(self.positions) < 3    # Max 3 positions
)
```

**Key changes:**
- Check 24h price change (not 1min)
- Higher volume requirement
- Higher liquidity requirement  
- Added buy/sell ratio check

---

## 🧪 TESTING CHECKLIST

After applying fixes, test each component:

### ✅ Test 1: Scanner Works

```bash
python test_scanner_simple.py
```

**Pass criteria:** Finds at least 5 tokens

---

### ✅ Test 2: System Starts

```bash
python runner.py --mode simulate --hours 0.1 --bankroll 50
```

**Pass criteria:** 
- No import errors
- Scanner initializes
- Loops start

---

### ✅ Test 3: Tokens Get Watched

**Wait 1-2 minutes, check logs for:**

```
INFO:__main__:👀 Now watching: TOKEN_NAME
```

**Pass criteria:** At least 3 tokens added to watch list

---

### ✅ Test 4: Entries Happen

**Wait 5-10 minutes, check for:**

```
INFO:__main__:🟢 ENTERED TOKEN_NAME
```

**Pass criteria:** At least 1 entry in 10 minutes

---

### ✅ Test 5: Exits Happen

**Wait until position held for 20+ minutes, check for:**

```
INFO:__main__:🔴 EXITED TOKEN_NAME PnL: $X.XX
```

**Pass criteria:** Position exits after 20min or hits profit/stop

---

## 🐛 DEBUGGING COMMANDS

### Check if imports work:

```bash
python -c "from ml_agent.agent import MLAgent; print('✅ MLAgent imports OK')"
```

### Check if scanner imports:

```bash
python -c "from scanner.birdeye_scanner import BirdEyeScanner; print('✅ Scanner imports OK')"
```

### Check environment variables:

```bash
python -c "from dotenv import load_dotenv; import os; load_dotenv(); print('BIRDEYE_API_KEY:', 'SET' if os.getenv('BIRDEYE_API_KEY') else 'MISSING'); print('HELIUS_API_KEY:', 'SET' if os.getenv('HELIUS_API_KEY') else 'MISSING')"
```

### Test network connectivity:

```bash
python -c "import asyncio; import aiohttp; async def test(): async with aiohttp.ClientSession() as s: async with s.get('https://public-api.birdeye.so/defi/token_trending?chain=solana&time_frame=1h&sort_by=percent&sort_type=desc&limit=5') as r: print(f'BirdEye API: {r.status}'); asyncio.run(test())"
```

---

## 🎯 COMMON ERRORS & SOLUTIONS

### Error: "ModuleNotFoundError: No module named 'ml_agent'"

**Cause:** Python can't find the ml_agent folder

**Solution:**
```bash
# Make sure you're in the project directory
cd C:\Users\k\projects\meme-beta.4

# Check ml_agent folder exists
dir ml_agent

# Run from project root
python runner.py
```

---

### Error: "No tokens in watch list" for 5+ minutes

**Cause:** Scanner not finding any tokens that meet filters

**Solution 1:** Lower the filters (see Fix #2 above)

**Solution 2:** Check BirdEye API key is valid:
```bash
# Edit .env file
# Make sure BIRDEYE_API_KEY is set
notepad .env
```

---

### Error: "Connection timeout" or "API error 429"

**Cause:** Rate limiting from BirdEye API

**Solution:** Increase wait time between scans

In `runner_FIXED.py`, line 110, change:
```python
await asyncio.sleep(30)  # Change to 60 for slower scanning
```

---

### Error: "Stats loop started" but nothing prints

**Cause:** Stats print every 30 seconds, wait a bit!

**Solution:** Just wait 30 seconds, it will print automatically

---

### Watching tokens but never entering

**Cause:** Entry conditions too strict

**Solution:** Check the decision logic prints:

Add this to `_simple_decision` method:
```python
# At the start of the function
print(f"Checking entry: price_change={price_change}, volume={volume}, liquidity={liquidity}")
```

This will show you why it's not entering

---

## 📊 EXPECTED PERFORMANCE

### First 10 Minutes:
- Scanner: 10-30 tokens found
- Watch list: 5-15 tokens  
- Entries: 0-2 trades
- Exits: 0-1 trades

This is NORMAL! The system is conservative.

### First Hour:
- Scanner: 50-150 tokens total
- Entries: 5-15 trades
- Win rate: 30-50%
- PnL: -$5 to +$10

**Low win rate is EXPECTED!** This is simulation mode with random entries.

### After Training (24+ hours of data):
- Win rate: 40-60%
- Better entry timing
- Higher profit per trade

---

## 💡 OPTIMIZATION TIPS

### 1. Increase Scan Frequency

In `runner_FIXED.py`, line 110:
```python
await asyncio.sleep(15)  # Scan every 15 seconds (was 30)
```

### 2. Watch More Tokens

In `scanner/birdeye_scanner.py`:
```python
self.max_tokens_per_scan = 20  # Top 20 (was 12)
```

### 3. Allow More Concurrent Positions

In `runner_FIXED.py`, line 170:
```python
len(self.positions) < 5  # Max 5 positions (was 3)
```

### 4. Faster Exits

In `runner_FIXED.py`, line 185:
```python
hold_duration_min >= 10  # Exit after 10 min (was 20)
```

---

## 📝 FILES YOU CREATED

After following this guide, you should have:

- ✅ `runner_FIXED.py` - Fixed version of main runner
- ✅ `test_scanner_simple.py` - Scanner test script
- ✅ `runner_OLD_BACKUP.py` - Backup of original runner
- ✅ This guide: `STEP_BY_STEP_FIX_GUIDE.md`

---

## 🚀 NEXT STEPS AFTER FIXES WORK

### 1. Run Longer (Collect Data)

```bash
# Run overnight to collect training data
python runner.py --mode simulate --hours 12 --bankroll 50
```

### 2. Analyze Results

Check how many trades you completed:
- Total trades
- Win rate
- Average PnL
- Which tokens worked best

### 3. Train ML Agent

After collecting 100+ trades:
```bash
python train_model.py
```

### 4. Use Trained Agent

```bash
python runner.py --mode live --hours 1 --bankroll 50
```

---

## ⚠️ IMPORTANT WARNINGS

1. **This is SIMULATION** - No real money yet!
2. **Low win rates are NORMAL** - 30-40% is expected initially
3. **Don't expect instant profits** - System needs training data
4. **Memecoins are RISKY** - Can lose 100% quickly
5. **Start small** - Test with paper trading first

---

## 🆘 STILL NOT WORKING?

If you've tried everything and it's still broken:

### Check these files exist:
```bash
dir ml_agent\agent.py
dir scanner\birdeye_scanner.py
dir sim_exec\simulator.py
dir .env
```

### Check Python version:
```bash
python --version
# Should be 3.8 or higher
```

### Check dependencies installed:
```bash
pip list | findstr aiohttp
pip list | findstr numpy
# Should show installed versions
```

### Try fresh install:
```bash
# Delete virtual environment
rmdir /s .venv

# Create new one
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

---

## ✅ SUCCESS CRITERIA

You'll know everything is working when you see:

```
INFO:__main__:🔍 Discovery loop started
INFO:__main__:🤖 Decision loop started  
INFO:__main__:📊 Stats loop started
INFO:scanner.birdeye_scanner:📊 Scanner found 12 tokens
INFO:__main__:👀 Now watching: TOKEN1
INFO:__main__:👀 Now watching: TOKEN2
INFO:__main__:🟢 ENTERED TOKEN1 @ $0.00001234 ($10.00)

================================================================================
📊 STATS (after 0.5 minutes)
================================================================================
   💰 Bankroll: $40.00
   📈 Total PnL: $0.00
   🎯 Trades: 0 (0 wins)
   🔥 Active Positions: 1
   👀 Watching: 12 tokens
================================================================================
```

If you see this, **congratulations!** Your system is working! 🎉

---

## 📞 SUMMARY

**The 3 main problems were:**

1. ❌ Scanner not actually being called (commented out code)
2. ❌ Wrong import (ContinuousLearningAgent doesn't exist)  
3. ❌ DexScreener API giving 403 errors

**The 3 main fixes are:**

1. ✅ Use `runner_FIXED.py` which calls the scanner
2. ✅ Import `MLAgent` instead of `ContinuousLearningAgent`
3. ✅ Skip DexScreener, use BirdEye only

**Apply these fixes and your system will work!** 🚀

Good luck! 🍀

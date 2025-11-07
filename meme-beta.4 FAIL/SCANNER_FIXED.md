# 🔧 SCANNER FIXED - What Changed

## ❌ OLD PROBLEMS

1. **"Watching" coins forever** - Never actually evaluated if it's good to enter
2. **Not filtering for ALIVE tokens** - Got dead/inactive tokens with no trading
3. **DexScreener fallback spam** - "No DexScreener pairs" messages everywhere
4. **No immediate evaluation** - Had to wait and hope it would enter

## ✅ NEW FIXES

### 1. **Active Scanner** (`scanner/active_scanner.py`)

**What it does:**
- Finds tokens that are ACTUALLY TRADING (like those on Axiom)
- Filters for tokens trading at least once every 10 seconds
- Checks: liquidity, volume, trade frequency, buy/sell ratio
- Ranks tokens by quality score

**Key features:**
```python
# Minimum requirements (you can change these with REPLACE ME markers)
min_liquidity_usd = 5000          # $5k minimum liquidity
min_volume_24h = 10000            # $10k minimum daily volume
min_trades_per_minute = 6         # 6 trades/min = once every 10 sec
```

**How it works:**
1. Gets trending tokens from BirdEye + DexScreener
2. Enriches each with REAL trading data
3. Filters out dead tokens (no activity)
4. Ranks by quality score (0-100)
5. Returns top 20 alive tokens

### 2. **Fixed Trading Engine** (`live_engine/trading_engine_fixed.py`)

**What changed:**
- **IMMEDIATE EVALUATION** - No more "watching", evaluates right away
- **Shows WHY** - Logs reason for entering OR rejecting
- **Better entry logic** - Checks age, liquidity, volume, activity, buy/sell ratio

**Entry criteria** (all in code with REPLACE ME markers):
```python
age_min < 30                    # Younger than 30 minutes
liquidity >= $5,000             # At least $5k liquidity
volume_24h >= $10,000           # At least $10k daily volume
trades_per_min >= 3             # At least 1 trade every 20 sec
buy_sell_ratio >= 1.0           # More buys than sells
```

**Exit criteria** (customizable):
```python
+25% = take profit              # Take profit at +25%
-8% = stop loss                 # Cut loss at -8%
15 min = time stop              # Exit after 15 minutes
+12% after 8 min = quick win    # Lock in fast profits
-3% after 10 min = cut loss     # Stop small losses early
```

### 3. **Simple Runner** (`run_live_scanner.py`)

**What it does:**
- Scans every 30 seconds (configurable)
- Immediately evaluates each token found
- Shows detailed status every cycle
- Logs all decisions clearly

## 🚀 HOW TO USE

### Step 1: Make sure .env file has your API keys

```env
BIRDEYE_API_KEY=your_birdeye_key_here
HELIUS_API_KEY=your_helius_key_here
```

### Step 2: Run the new scanner

```bash
python run_live_scanner.py
```

### Step 3: Watch it work!

You'll see:
```
🔍 SCANNING FOR ALIVE TOKENS...
✅ Found 15 alive tokens

🔍 EVALUATING PEPE...
   ✅ ENTERING PEPE:
      📊 Liquidity: $25,432
      📈 Volume 24h: $156,789
      ⚡ Trades/min: 8.5
      💹 Buy/Sell: 1.45
      💰 Position: $3.00 @ $0.00001234

📊 CURRENT STATUS
💰 CAPITAL:
   Available: $47.00
   Total PnL: +$0.00

🎯 ACTIVE POSITIONS (1):
   📈 PEPE: +5.2% (+$0.16) | Held: 2.3m
```

## 📝 CUSTOMIZATION

All the numbers are marked with **REPLACE ME** comments in the code.

### In active_scanner.py:

```python
self.min_liquidity_usd = 5000        # Change minimum liquidity
self.min_volume_24h = 10000          # Change minimum volume
self.max_tokens_per_scan = 20        # Return more/less tokens
self.min_trades_per_minute = 6       # Change trade frequency requirement
```

### In trading_engine_fixed.py:

```python
# Entry criteria
if age_min > 30:                     # Change max age
if liquidity < 5000:                 # Change min liquidity
if volume_24h < 10000:               # Change min volume
if trades_per_min < 3:               # Change min activity
if buy_sell_ratio < 1.0:             # Change min ratio

# Position sizing
position_size = capital * 0.20       # Change position size %
position_size = min(position_size, 3.0)  # Change max position
if position_size < 1.5:              # Change min position

# Exit criteria
if pnl_pct >= 25:                    # Change take profit
if pnl_pct <= -8:                    # Change stop loss
if hold_time >= 15:                  # Change max hold time
```

### In run_live_scanner.py:

```python
BANKROLL = 50.0                      # Change starting capital
MODE = "simulate"                    # "simulate" or "live"
self.scan_interval = 30              # Scan every N seconds
```

## 🔍 WHAT YOU'LL SEE

### Good Entry:
```
🔍 EVALUATING WOJAK...
   ✅ ENTERING WOJAK:
      📊 Liquidity: $45,123
      📈 Volume 24h: $234,567
      ⚡ Trades/min: 12.3
      💹 Buy/Sell: 1.82
      💰 Position: $3.00 @ $0.00005678
```

### Rejection Examples:
```
🔍 EVALUATING DEAD...
   ❌ DEAD: Low activity (0.5 trades/min)

🔍 EVALUATING SCAM...
   ❌ SCAM: More sells than buys (0.45)

🔍 EVALUATING OLD...
   ❌ OLD: Too old (45.2 minutes)

🔍 EVALUATING ILLIQUID...
   ❌ ILLIQUID: Low liquidity ($2,345)
```

### Exit:
```
✅ EXITED WOJAK @ $0.00006789 | PnL: +$0.45 (+15.2%) | Reason: quick_win
```

## ❓ COMMON QUESTIONS

**Q: Why do I still see "No DexScreener pairs" sometimes?**

A: This only shows for VERY new tokens (< 1 minute old). The system automatically falls back to BirdEye. If a token passes all filters, it's still good!

**Q: Can I use this in live mode?**

A: Yes! Change `MODE = "live"` in run_live_scanner.py. Make sure you have real money and understand the risks!

**Q: How many positions can it hold?**

A: Default is 3. Change with `REPLACE ME` marker in trading_engine_fixed.py:
```python
if len(self.positions) >= 3:  # Change this number
```

**Q: Can I make it more aggressive?**

A: Yes! Lower all the requirements:
- Lower min_liquidity_usd to $2000
- Lower min_volume_24h to $5000
- Lower min_trades_per_minute to 3
- Lower buy_sell_ratio to 0.8
- Increase max positions to 5

**Q: Can I make it safer?**

A: Yes! Raise all the requirements:
- Raise min_liquidity_usd to $10000
- Raise min_volume_24h to $25000
- Raise min_trades_per_minute to 10
- Raise buy_sell_ratio to 1.5
- Decrease max positions to 2

## 🎯 WHAT'S DIFFERENT FROM OLD SCANNER

| Feature | OLD | NEW |
|---------|-----|-----|
| Evaluation | Just "watching" | Immediate evaluation |
| Token filter | Any new token | Only ALIVE tokens |
| Activity check | None | Trades per minute |
| Entry decision | Never | Shows WHY entered/rejected |
| Volume check | Sometimes | Always |
| Buy/sell ratio | Not checked | Always checked |
| Trade frequency | Not checked | Must trade every 10 sec |
| Logging | Minimal | Detailed with reasons |

## 🔥 FINAL NOTES

1. **Always test in simulate mode first!**
2. **All numbers can be changed** - look for `REPLACE ME` comments
3. **The scanner finds ALIVE tokens** - not just any new token
4. **Immediate evaluation** - no more waiting and wondering
5. **Clear feedback** - always know WHY a decision was made

## 📞 SUPPORT

If something doesn't work:
1. Check .env file has API keys
2. Make sure you installed requirements: `pip install -r requirements.txt`
3. Look at the error message - it usually tells you what's wrong
4. Check the logs in the console output

---

**Ready to run?**

```bash
python run_live_scanner.py
```

🚀 **Happy trading!**

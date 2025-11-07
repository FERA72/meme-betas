# 🔧 DEBUG GUIDE - Making The Bot Post

## Problem: Bot Not Posting Anything

### ✅ What I Fixed

1. **LOWERED ALL THRESHOLDS** - Made filters much more permissive
2. **NEWEST FIRST** - Bot now processes newest transactions first (not oldest)
3. **VERBOSE OUTPUT** - Shows exactly what it's doing and why

### 🎯 Quick Test Right Now

```powershell
cd C:\Users\k\projects\meme-beta
.\.venv\Scripts\Activate

# Run burst scan with VERY relaxed settings
python -m scripts.scan_recent --limit 300 --min-score 20 --max-posts 5 --verbose
```

This will:
- Check 300 recent transactions
- Show every token it finds with age
- Post anything scoring 20+ (very low bar)
- Be verbose about what's happening

### 📊 New Thresholds (Much More Permissive)

**In runner.py:**
```python
MIN_SCORE = 40           # Was 50
MAX_AGE_MIN = 30         # Was 5 (now accepts tokens up to 30 min old)
MIN_LIQ_USD = 5000       # Was 15000
MIN_MCAP_USD = 0         # Was 100000 (now ignores mcap)
FDV_LIQ_MAX = 200        # Was 80 (much more relaxed rug check)
```

**Fresh grace periods:**
```python
SUPER_FRESH_MIN = 5      # Under 5 min = only $1000 liq needed
FRESH_GRACE_MIN = 10     # Under 10 min = only $1500 liq needed
```

### 🔍 What You'll See Now

```
[scan] Fetching 300 Raydium signatures (newest first)...
[scan] Got 300 signatures
  → WOOF age=2.3m liq=$8,400 mc=$120,000
    ✓ PASSED - Score=54
    ✅ POSTED! WOOF score=54 | liq=$8,400 | age=2.3m
```

### 🎯 If Still Nothing Posts

Run this to see EVERYTHING:

```powershell
python -m scripts.scan_recent --limit 500 --min-score 10 --max-posts 10 --verbose
```

This is **extremely** permissive and will show you:
- Every transaction checked
- Every mint found
- Why each one passed or failed

### 📈 Output Explained

**Good output (token will be posted):**
```
  → ABC age=3.2m liq=$6,500 mc=$85,000
    ✓ PASSED - Score=48
    ✅ POSTED! ABC score=48 | liq=$6,500 | age=3.2m
```

**Rejected output:**
```
  → XYZ age=45.8m liq=$2,300 mc=$50,000
       too old: 45.8m > 30m
```

**Filtered output:**
```
  → QQQ age=5.1m liq=$800 mc=$20,000
       fails: liq $800 < $1,000
```

### 🔧 Tuning After You See Results

Once you start seeing posts, you can raise thresholds:

**Edit .env:**
```env
# Start tightening after you see it works
MIN_SCORE=50             # Raise from 40
MAX_AGE_MIN=15           # Lower from 30
MIN_LIQ_USD=8000         # Raise from 5000
```

### ⚡ Run The Live Bot

```powershell
python .\runner.py
```

You'll see:
```
[Helius] loop started - PRIORITIZING NEWEST COINS!
[Config] MIN_SCORE=40, MAX_AGE=30m, MIN_LIQ=$5,000
[tick] Processing 100 signatures (newest first)...
  TX #1 age=0.5m, mints=4
    → PUPPY age=0.8m liq=$12,100 mc=$180,000
      ✓ PASSED FILTERS - Score=62
      ✅ POSTED! PUPPY score=62 liq=$12,100 age=0.8m
```

### 🎓 Understanding Ages

The bot shows ages correctly now:
- `TX #1 age=0.5m` = Transaction happened 0.5 minutes ago
- `→ PUPPY age=0.8m` = Token pair created 0.8 minutes ago

**Newest transactions come first!**

### 🚨 Critical Settings

Make sure in `.env`:
```env
DRY_RUN=0                # Set to 0 to actually post!
DISCORD_WEBHOOK=your_url_here
HELIUS_API_KEY=your_key_here
```

### 📊 Expected Behavior

With these relaxed settings, you should see posts within:
- **Burst scan**: Immediately (checks 300+ transactions)
- **Live bot**: Within 1-5 minutes of starting

### 💡 Pro Tips

1. **Start with burst scan** - Instant feedback
2. **Watch the ages** - Should see 0-30 minute old tokens
3. **Check liquidity** - Tokens with $5k+ liq should pass
4. **Verify DRY_RUN=0** - Otherwise it just prints

### 🔍 Still Not Working?

Run this diagnostic:

```powershell
python -c "from core.config import DRY_RUN, DISCORD_WEBHOOK, HELIUS_API_KEY; print('DRY_RUN:', DRY_RUN); print('WEBHOOK:', bool(DISCORD_WEBHOOK)); print('HELIUS:', HELIUS_API_KEY[:20] + '...')"
```

Should show:
```
DRY_RUN: False
WEBHOOK: True
HELIUS: de3f4921-4cb3-4e7a...
```

### ✅ Success Indicators

You're good when you see:
```
[Summary] sigs=100 mints=147 fresh(<30m)=52 passed_filters=18 score≥40=8 POSTED=3
```

This means:
- Checked 100 transactions
- Found 147 mints total
- 52 were fresh enough
- 18 passed liquidity filters
- 8 scored 40+
- Posted 3 to Discord ✅

---

**Try the burst scan now and tell me what you see!**

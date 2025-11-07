# 🚀 HOW TO USE

## Step 1: Clean Up Garbage Files

```bash
DELETE_GARBAGE.bat
```

## Step 2: Run The System

### Train AI (Real Market Data, No Money Risk)
```bash
python complete_runner.py --mode simulate --bankroll 50 --hours 4
```

### Trade Live (Real Money)
```bash
python complete_runner.py --mode live --bankroll 50
```

## What You'll See

```
🔍 Scanner found 8 new tokens

❌ REJECTED PEPE: too old (45min)
❌ REJECTED WOJAK: curve too early (5.2% < 10%)
❌ REJECTED DOGE: low liquidity ($1,234 < $3k)

🟢 ENTERED BONK @ $0.00001234 ($2.00) | Curve: 35.7%, Age: 8min, Source: pumpfun

✅ EXITED BONK @ $0.00001543 | PnL: +$0.45 (+22.5%) | Reason: quick_win

📊 STATS (after 10.5 minutes)
   Bankroll: $48.45
   Total PnL: -$1.55
   Win rate: 66.7%
```

## Enable More Logging (Optional)

To see ALL rejections, edit `complete_runner.py` line 17:

```python
logging.basicConfig(
    level=logging.DEBUG,  # Change from INFO
    ...
)
```

## That's It

Read `REAL_FIX.md` for details on what was fixed.

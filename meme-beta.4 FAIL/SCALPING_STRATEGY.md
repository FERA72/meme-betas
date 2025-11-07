# 🎯 SCALPING STRATEGY - FIXED

## What It Does Now

**SCALPS EARLY PUMPS** - catches tokens at 5-20% bonding curve, rides the pump, exits FAST.

## Entry Criteria

### PumpFun Tokens:
- ✅ **5-20% bonding curve** (VERY early pregame)
- ✅ **< 10 minutes old** (fresh only)
- ✅ **3+ buys** (some activity)

### BirdEye/Dex Tokens:
- ✅ **$5K+ liquidity** (not dead)
- ✅ **$500+ volume 1h** (active now)

## Exit Strategy

**FAST EXITS:**
- ✅ **+15% profit** → exit (take the win)
- ✅ **-5% loss** → exit (cut fast)
- ✅ **5 min hold** → exit (don't bag hold)
- ✅ **+10% in <2min** → exit (quick scalp)

## Position Sizing

- **$1.50-$2.50** per trade (small positions)
- **Max 3 positions** at once
- **20% of capital** per trade

## How To Run

```bash
python complete_runner.py --mode simulate --bankroll 50 --hours 1
```

## What You'll See

```
✅ ENTERING BONK: Curve 8.2%, Age 3.1min, Buys 5
✅ EXITED BONK @ $0.00001543 | PnL: +$0.35 (+17.5%) | Reason: take_profit

✅ ENTERING PEPE: Curve 12.4%, Age 5.2min, Buys 8
❌ EXITED PEPE @ $0.00000987 | PnL: -$0.10 (-5.0%) | Reason: stop_loss
```

## The Strategy

1. **Catch early** (5-20% curve)
2. **Exit fast** (+15% or -5%)
3. **Don't hold** (max 5 min)
4. **Many small wins** > few big wins

## Delete Garbage

```bash
DELETE_GARBAGE.bat
```

That's it. Now it SCALPS properly.

# 📊 HOW TO VIEW YOUR TRADING LOGS

## ✅ What Changed:

### 1. **Dashboard Now Shows TOP 5 Biggest Wins/Losses**
   - Before: Showed last 5 trades (might be boring)
   - Now: Shows 5 MOST SIGNIFICANT trades (biggest % moves)
   - Special emojis:
     - 🚀 HUGE WIN (50%+)
     - 💎 BIG WIN (20%+)
     - ✅ WIN (any positive)
     - ❌ LOSS (any negative)
     - 💀 BIG LOSS (-20% or worse)

### 2. **New Command: `view_logs.py`**
   - See ALL your trades after simulation
   - Filter by wins/losses
   - Sort by different criteria
   - Get detailed stats

---

## 🚀 HOW TO USE:

### After Simulation Ends:

```powershell
# See ALL trades (summary view)
python view_logs.py

# See only winning trades
python view_logs.py --wins

# See only losing trades
python view_logs.py --losses

# See top 10 best trades
python view_logs.py --top 10

# See bottom 10 worst trades
python view_logs.py --bottom 10

# See detailed info for each trade
python view_logs.py --detailed

# Combine options
python view_logs.py --wins --detailed  # All wins with full details
python view_logs.py --top 5 --detailed  # Top 5 with full details
```

---

## 📊 What You'll See:

### Summary Stats:
```
📊 TRADE SUMMARY
════════════════════════════════════════════
   Total Trades: 45
   Winning Trades: 27 (60.0%)
   Losing Trades: 18

   Total PnL: $+12.50
   Average PnL: $+0.28
   Average Win: $+0.85
   Average Loss: $-0.45

   🏆 Best Trade: GHOST (+125.5% / $+3.76)
   💀 Worst Trade: RUG (-95.2% / $-4.76)
════════════════════════════════════════════
```

### Trade Table:
```
ALL TRADES (45 trades)
════════════════════════════════════════════════════════════════════════════
#    SYMBOL     ENTRY PRICE      EXIT PRICE       PNL %        PNL $        REASON
────────────────────────────────────────────────────────────────────────────
✅ 1  GHOST      $0.00001234      $0.00002789      +125.89%     $+3.76       take_profit
✅ 2  MOON       $0.00005678      $0.00006812      +20.00%      $+0.60       take_profit
❌ 3  RUG        $0.00009999      $0.00000482      -95.18%      $-4.76       rugged
✅ 4  PUMP       $0.00001111      $0.00001555      +40.00%      $+1.20       take_profit
❌ 5  DUMP       $0.00002222      $0.00001999      -10.03%      $-0.30       stop_loss
...
```

### Detailed View (`--detailed`):
```
📋 DETAILED TRADE LOG
════════════════════════════════════════════════════════════════════════════

Trade #1 ✅ GHOST
   Mint: ABCxyz123...
   Entry Time: 2025-10-15 10:30:45
   Exit Time: 2025-10-15 10:52:12
   Hold Duration: 21.5 minutes
   Entry Price: $0.00001234
   Exit Price: $0.00002789
   Amount: $3.00
   PnL: +125.89% ($+3.76)
   Exit Reason: take_profit
   🔗 https://dexscreener.com/solana/ABCxyz123...
```

---

## 💡 Examples:

### Find Your Best Trade:
```powershell
python view_logs.py --top 1 --detailed
```

### See All Big Wins (50%+):
```powershell
python view_logs.py --wins --detailed | findstr "HUGE WIN"
```

### Count How Many Rugs You Hit:
```powershell
python view_logs.py --losses | findstr "rugged"
```

### See Your Last 10 Trades:
```powershell
python view_logs.py --sort time | tail -10
```

---

## 🎯 Dashboard vs Logs:

| Feature | Dashboard (Live) | view_logs.py (After) |
|---------|------------------|---------------------|
| **When** | During simulation | After simulation ends |
| **Shows** | TOP 5 biggest movers | ALL trades |
| **Updates** | Real-time | Static snapshot |
| **Filters** | None | Wins, losses, top N, etc |
| **Details** | Basic | Full details available |

---

## 📋 Full Command List:

```powershell
# Basic views
python view_logs.py                    # All trades (table)
python view_logs.py --detailed         # All trades (detailed)

# Filter by result
python view_logs.py --wins             # Only winners
python view_logs.py --losses           # Only losers

# Top/Bottom N
python view_logs.py --top 10           # Top 10 by PnL %
python view_logs.py --bottom 10        # Bottom 10 by PnL %

# Sort options
python view_logs.py --sort pnl_pct     # Sort by PnL % (high to low)
python view_logs.py --sort pnl_usd     # Sort by PnL $ (high to low)
python view_logs.py --sort time        # Sort by time (oldest first)

# Combinations
python view_logs.py --wins --top 5 --detailed      # Top 5 wins, detailed
python view_logs.py --losses --bottom 3            # 3 worst losses
python view_logs.py --sort pnl_pct --detailed      # All trades sorted by %, detailed
```

---

## 🐛 Troubleshooting:

### "No trades file found"
- You need to run simulation first
- File created: `simulation_trades.jsonl`

### "No completed positions found"
- Trades need both BUY and SELL to be complete
- Open positions won't show up until closed

### Want to clear old data?
```powershell
# Backup first!
copy simulation_trades.jsonl simulation_trades_backup.jsonl

# Then delete
del simulation_trades.jsonl

# Start fresh simulation
python complete_runner.py --mode simulate --hours 4
```

---

## 🎉 Summary:

**During Simulation:**
- Dashboard shows TOP 5 most significant trades (biggest % moves)
- Updates in real-time

**After Simulation:**
- Run `python view_logs.py` to see EVERYTHING
- Filter, sort, and analyze your trades
- Get detailed stats and links

**Best Practice:**
1. Let simulation run for 4+ hours
2. Stop it (Ctrl+C)
3. Run `python view_logs.py --detailed` to see everything
4. Analyze your wins/losses
5. Train model: `python training/train_from_db.py`
6. Run live: `python complete_runner.py --mode live`

---

## 🚀 Quick Start After Simulation:

```powershell
# See summary
python view_logs.py

# Find your best trade
python view_logs.py --top 1 --detailed

# See all wins
python view_logs.py --wins

# See all losses (learn from mistakes!)
python view_logs.py --losses --detailed
```

**That's it!** 🎊

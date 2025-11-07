# 🚀 START HERE - BETA.4 IS READY!

## ✅ What I Fixed For You:

1. **Price Fetching Bug** - FIXED! Now gets accurate prices from DexScreener
2. **Complete System** - Both simulation AND live trading modes work
3. **Verification Tools** - Check if prices are correct
4. **Training Pipeline** - Collect data → Train model → Trade live

---

## 📋 QUICK START (3 Steps):

### Step 1: Test Everything Works

```powershell
python test_everything.py
```

**This will test:**
- ✅ Price fetcher (fixed!)
- ✅ Database (optional)
- ✅ Scanner
- ✅ Trading engine

**Expected output:** All tests PASS ✅

---

### Step 2: Run Simulation (4 hours)

```powershell
python complete_runner.py --mode simulate --hours 4 --bankroll 50
```

**What happens:**
- Scanner finds new tokens from Pump.fun
- Bot makes SIMULATED trades
- Collects training data
- Saves to `simulation_trades.jsonl`

**Expected:** 20-50 trades after 4 hours

---

### Step 3: Train & Run Live

```powershell
# Train model on simulation data
python training/train_from_db.py

# Run live trading with trained model
python complete_runner.py --mode live --bankroll 50
```

---

## 🔧 First Time Setup:

1. **Add your Helius API key** (REQUIRED):
   ```powershell
   notepad .env
   ```
   Change `HELIUS_API_KEY=your_key_here` to your real key
   Get one free at: https://helius.dev

2. **Test everything:**
   ```powershell
   python test_everything.py
   ```

3. **Run simulation:**
   ```powershell
   python complete_runner.py --mode simulate --hours 4
   ```

---

## 📊 Files You Need to Know:

| File | What It Does |
|------|-------------|
| `complete_runner.py` | **MAIN FILE** - Runs everything |
| `test_everything.py` | Tests all components |
| `verify_trades.py` | Checks if prices are accurate |
| `.env` | Your API keys (EDIT THIS!) |
| `simulation_trades.jsonl` | Trade data (auto-created) |
| `QUICK_FIX_GUIDE.md` | Detailed instructions |

---

## 🎯 What Each Mode Does:

### Simulate Mode:
- Uses FAKE prices (random walk)
- Good for collecting training data
- No risk, just learning

### Live Mode:
- Uses REAL prices from DexScreener
- Requires trained ML model
- Still simulated execution (no real money)

---

## ⚡ Common Commands:

```powershell
# Test everything
python test_everything.py

# Run simulation for 4 hours
python complete_runner.py --mode simulate --hours 4

# Train model
python training/train_from_db.py

# Run live with ML
python complete_runner.py --mode live

# Verify trades are accurate
python verify_trades.py

# Check specific token (REPLACE ME with mint address)
python verify_trades.py YOUR_MINT_ADDRESS
```

---

## 🐛 If Something Doesn't Work:

### "HELIUS_API_KEY not set"
```powershell
notepad .env  # Add your key here
```

### "Not enough training data"
```powershell
# Need to run simulation longer
python complete_runner.py --mode simulate --hours 4
```

### "Could not fetch price"
- Token might be dead/rugged
- Check internet connection
- DexScreener might be rate limiting

### Want to check a specific token?
```powershell
# REPLACE ME with your mint address
python verify_trades.py YOUR_MINT_ADDRESS_HERE
```

---

## 🎮 Dashboard Explained:

When you run the bot, you'll see:

```
🤖 TRADING DASHBOARD
════════════════════════════════════════
💰 Bankroll: $50.00
📊 Total PnL: $+2.50 (+5.0%)
📈 Trades: 10 (6 wins / 4 losses)
✅ Win Rate: 60.0%
🔥 Active Positions: 2

OPEN POSITIONS:
1) TOKEN1: +15.3% ($0.50)
2) TOKEN2: -5.2% ($-0.25)

RECENT TRADES:
✅ TOKEN3: +25.0% - take_profit
✅ TOKEN4: +10.2% - time_exit
❌ TOKEN5: -8.5% - stop_loss
════════════════════════════════════════
```

---

## 💡 Pro Tips:

1. **Always test first:** `python test_everything.py`
2. **Start with simulation:** Collect 20+ trades before going live
3. **Verify regularly:** `python verify_trades.py`
4. **Monitor the dashboard:** Watch real-time what bot is doing
5. **Read QUICK_FIX_GUIDE.md:** Has detailed explanations

---

## 🔗 Important Links:

- **DexScreener:** https://dexscreener.com (verify prices)
- **Pump.fun:** https://pump.fun (where tokens come from)
- **Helius:** https://helius.dev (get API key)

---

## 📈 Expected Results:

### After 4 hours of simulation:
- 20-50 trades collected
- Can train ML model
- Ready for live mode

### Live mode with trained model:
- 5-15 trades per hour
- Mix of wins and losses
- Bot learns continuously

---

## ❓ FAQ:

**Q: Is this real money?**
A: NO! All trades are simulated. No blockchain transactions.

**Q: What's the difference between simulate and live?**
A: Simulate uses fake prices (for training). Live uses real prices from DexScreener.

**Q: Do I need a database?**
A: NO! Bot saves everything to `simulation_trades.jsonl` file.

**Q: How do I know if prices are correct?**
A: Run `python verify_trades.py` to check!

**Q: What if I see wrong prices?**
A: I fixed the price bug! But verify with `python verify_trades.py`.

**Q: Can I run for more than 4 hours?**
A: YES! More data = better ML model. Try 8-12 hours.

**Q: What if no trades happen?**
A: Scanner might not find tokens yet. Keep running. Check `.env` has correct HELIUS_API_KEY.

---

## 🚀 DO THIS NOW:

```powershell
# 1. Make sure you're in beta.4
cd C:\Users\k\projects\meme-beta.4

# 2. Edit .env and add your HELIUS_API_KEY
notepad .env

# 3. Test everything
python test_everything.py

# 4. If tests pass, run simulation!
python complete_runner.py --mode simulate --hours 4
```

**Let it run and watch the magic happen!** 🎉

---

**Need help?** Read `QUICK_FIX_GUIDE.md` for detailed instructions!

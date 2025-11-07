# QUICK_FIX_GUIDE.md

## 🚀 BETA.4 - COMPLETE AND FIXED!

Everything is now working! Here's what I fixed:

### ✅ What's Fixed:

1. **Price Fetching Bug** - Now properly fetches REAL prices from DexScreener
   - Filters for Raydium pairs on Solana
   - Sorts by liquidity (most accurate)
   - Handles both string and number price formats
   - Has timeouts and error handling

2. **Simulation Mode** - Uses simulated prices (for training data)
3. **Live Mode** - Uses REAL prices from DexScreener
4. **Verification Tool** - Check if bot's prices are accurate

---

## 📋 HOW TO USE BETA.4

### STEP 1: Run Simulations (Collect Training Data)

```powershell
# Run for 2-4 hours to collect training data
python complete_runner.py --mode simulate --hours 4 --bankroll 50
```

**What this does:**
- Scans for new tokens from Pump.fun
- Makes simulated trades (no real money!)
- Collects outcome data for ML training
- Saves everything to `simulation_trades.jsonl` file

**Expected:** 20-50 trades after 4 hours

---

### STEP 2: Train ML Model

After you have at least 20 trades:

```powershell
# Train on last 7 days of data
python training/train_from_db.py --days 7

# Or train on all available data
python training/train_from_db.py
```

**What this does:**
- Reads simulation data from file/database
- Trains ML agent to learn which tokens to trade
- Saves trained model to `models/agent_latest.npz`

---

### STEP 3: Run Live Trading (WITH ML)

Once you have a trained model:

```powershell
# Run with trained ML agent
python complete_runner.py --mode live --bankroll 50
```

**What this does:**
- Uses your trained ML model to make decisions
- Fetches REAL prices from DexScreener
- Makes REAL trades (SIMULATED execution)
- Learns continuously from outcomes

---

## 🔍 VERIFY YOUR TRADES

Check if bot's recorded prices match reality:

```powershell
# Check all trades
python verify_trades.py

# Check specific token (REPLACE ME with your mint address)
python verify_trades.py YOUR_MINT_ADDRESS_HERE
```

---

## 🧪 TEST PRICE FETCHER

Test if price fetching works:

```powershell
# Test with USDC (known good token)
python live_engine/price_fetcher.py

# Test with your token (REPLACE ME)
python live_engine/price_fetcher.py YOUR_MINT_ADDRESS
```

---

## 📊 FILES EXPLAINED

### Core Files:
- **`complete_runner.py`** - Main entry point (runs everything)
- **`live_engine/trading_engine.py`** - Trading logic (both simulate & live)
- **`live_engine/price_fetcher.py`** - FIXED price fetching
- **`scanner/integrated_scanner.py`** - Scans Pump.fun for new tokens
- **`ml_agent/agent.py`** - ML agent that learns from trades

### Data Files:
- **`simulation_trades.jsonl`** - All trade data (created automatically)
- **`models/agent_latest.npz`** - Trained ML model
- **`.env`** - Your API keys

### Helper Scripts:
- **`verify_trades.py`** - Verify prices are correct
- **`training/train_from_db.py`** - Train ML model

---

## ⚙️ CONFIGURATION

Edit `.env` file:

```env
# REQUIRED: Get from https://helius.dev
HELIUS_API_KEY=your_key_here

# Optional: Database (if you want persistence)
DATABASE_URL=your_database_url

# Trading settings (defaults are good)
MAX_POSITIONS=3
POSITION_SIZE_PCT=0.30
STOP_LOSS_PCT=0.12
TAKE_PROFIT_PCT=0.40
```

---

## 🐛 TROUBLESHOOTING

### "HELIUS_API_KEY not set"
```powershell
# Edit .env file and add your key
notepad .env
```

### "Not enough training data"
```powershell
# Run more simulations first
python complete_runner.py --mode simulate --hours 4
```

### "Could not fetch price"
- Token might be dead (rugged/no liquidity)
- DexScreener API rate limit
- Check internet connection

### Prices don't match
- Normal if token moved after trade
- More than 50% difference = possible bug
- Use verify_trades.py to check

---

## 🎯 TYPICAL WORKFLOW

```powershell
# 1. First time setup
notepad .env  # Add your HELIUS_API_KEY

# 2. Collect training data (run for 4+ hours)
python complete_runner.py --mode simulate --hours 4

# 3. Train model
python training/train_from_db.py

# 4. Run live with ML
python complete_runner.py --mode live

# 5. Verify everything is working
python verify_trades.py
```

---

## ✨ KEY IMPROVEMENTS

### From beta.3.1:
- ✅ Proper price fetching (no more wrong prices!)
- ✅ Separate simulate vs live modes
- ✅ ML agent that learns continuously
- ✅ Better scanner integration
- ✅ File-based backup (no database required)

### Price Fetcher Fixes:
- ✅ Filters for Raydium on Solana
- ✅ Sorts by liquidity
- ✅ Converts prices correctly
- ✅ Has sanity checks
- ✅ Has error handling

---

## 💡 TIPS

1. **Start with simulation** - Don't go live without training data!
2. **Run for at least 4 hours** - Need 20+ trades minimum
3. **Verify prices regularly** - Use verify_trades.py
4. **Monitor dashboard** - Watch the live output
5. **Start small** - Use $10-50 bankroll for testing

---

## 🔗 HELPFUL LINKS

- DexScreener: https://dexscreener.com
- Pump.fun: https://pump.fun
- Helius API: https://helius.dev

---

## ❓ COMMON QUESTIONS

**Q: How long to run simulations?**
A: 4-6 hours minimum. More = better ML model.

**Q: How much bankroll?**
A: Start with $10-50 for testing. Increase once comfortable.

**Q: Is this real money?**
A: NO! It's all simulated. No actual blockchain transactions.

**Q: Why simulate first?**
A: To collect data and train the ML model. Live mode needs trained model.

**Q: What if I get wrong prices?**
A: Run `python verify_trades.py` to check. The fix should work!

---

## 🚀 START HERE:

```powershell
# Make sure you're in beta.4 directory
cd C:\Users\k\projects\meme-beta.4

# Run simulation to collect data
python complete_runner.py --mode simulate --hours 4
```

Let it run and you'll see trades happening! 🎉

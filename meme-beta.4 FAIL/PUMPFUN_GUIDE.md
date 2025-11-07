# 🎪 PUMP.FUN TRADING GUIDE

**Complete strategy for trading bonding curve tokens**

---

## 🎯 What is Pump.fun?

Pump.fun is a token launchpad on Solana that uses a **bonding curve** instead of traditional liquidity pools.

### Traditional DEX (Raydium):
```
1. Creator adds liquidity ($10k SOL + tokens)
2. Trading happens in AMM pool
3. Creator can rug pull by removing liquidity
4. You enter after pool is created
```

### Pump.fun Bonding Curve:
```
1. Creator pays ~0.02 SOL to launch
2. Tokens sold via bonding curve (no pool yet!)
3. NO rug pull risk (curve is trustless)
4. You enter BEFORE pool exists
5. At ~$69k market cap → Graduates to Raydium
```

---

## 📈 Bonding Curve Explained

### What is a Bonding Curve?

A mathematical formula that determines price based on supply:

```
Price = Base_Price × (1 + Supply_Sold / Total_Supply)^2

Example:
- Start: $0.000001 (0% sold)
- 10% sold: $0.000012
- 50% sold: $0.000250
- 100% sold: $0.001000 (graduation!)
```

### Key Metrics:

| Metric | Value |
|--------|-------|
| Total Supply | 1,000,000,000 tokens (1 billion) |
| Tokens for Sale | 800,000,000 (80%) |
| Creator Gets | 200,000,000 (20%) |
| Target SOL | ~85 SOL to graduate |
| Target MC | ~$69,000 at graduation |
| Final Price | ~$0.000069 at graduation |

### Curve Phases:

```
0-10%     │ SEEDING      │ Very early, high risk
10-25%    │ SWEET SPOT   │ ✅ BEST ENTRY
25-50%    │ GROWTH       │ Good entry still
50-70%    │ MATURE       │ Less upside
70-90%    │ LATE         │ Near graduation
90-100%   │ GRADUATION   │ About to list on Raydium
```

---

## 🎯 Trading Strategy

### 1. Entry Criteria

**REQUIRED:**
- ✅ Curve progress: 10-70%
- ✅ Minimum buyers: 30 unique wallets
- ✅ Holder retention: >50%
- ✅ Buyer momentum: Positive (growing buyers)
- ✅ Age: <30 minutes old

**IDEAL (Sweet Spot):**
- 🎯 Curve progress: 10-40%
- 🎯 Buyers: 50-200 (not too few, not too many)
- 🎯 Retention: >60%
- 🎯 Momentum: >1.5× (accelerating)
- 🎯 Age: 5-15 minutes

**AVOID:**
- ❌ <5% curve (too early, no validation)
- ❌ >80% curve (too late, about to graduate)
- ❌ <30 buyers (not enough interest)
- ❌ <40% retention (people dumping)
- ❌ Declining momentum (losing interest)

### 2. Position Sizing

**For $50 Bankroll:**

```yaml
Curve Progress → Position Size:
  10-30%: $20 (aggressive - early entry)
  30-50%: $15 (moderate)
  50-70%: $10 (conservative - late entry)
  >70%:   $5  (very small - exit signal)
```

**Risk Multipliers:**
- High retention (>70%): 1.0× (full size)
- Medium retention (50-70%): 0.75× (75% size)
- Low retention (<50%): 0.5× (50% size)

### 3. Entry Execution

**Option A: Single Entry (Simple)**
```
Enter full position at once when criteria met
```

**Option B: Micro-Entries (Better)**
```
Entry 1: 40% of position at first signal
Wait 2 minutes...
Entry 2: 30% of position if momentum continues
Wait 2 minutes...
Entry 3: 30% of position if still growing

Example with $20 position:
- Entry 1: $8 at 15% curve
- Entry 2: $6 at 17% curve
- Entry 3: $6 at 19% curve
```

### 4. Exit Strategy

**Multiple Exit Points:**

```yaml
Exit Ladder:

1. Scale-out at 50% curve:
   - Sell 30% of position
   - Lock in gains if entered at 15%
   - ROI: ~200-300%

2. Scale-out at 70% curve:
   - Sell another 40%
   - Near graduation, reduce risk
   - ROI: ~400-600%

3. Trail remaining 30%:
   - Hold through graduation
   - Exit on Raydium within 1 hour
   - OR set stop at -10% from peak
```

**Emergency Exits:**
- Stop loss: -15% from entry (bonding curve volatility)
- Time stop: 60 minutes (if stalled on curve)
- Momentum stop: If buyers decline 50%

### 5. Graduation Strategy

**What happens at 100% curve:**
1. Bonding curve completes
2. ~$12k of SOL + 200M tokens → Raydium pool
3. High volatility (price can spike or crash)
4. New buyers enter from Raydium
5. Original buyers often take profit

**Two Approaches:**

**A) Exit Before Graduation (Safe):**
```
- Sell at 70-80% curve
- Take profit before volatility
- Miss potential Raydium pump
- Avoid potential dump
```

**B) Ride Through Graduation (Risky):**
```
- Hold through 100%
- Capture Raydium listing pump
- Exit within 1 hour of graduation
- High risk, high reward
```

**Our Recommendation:** Exit 70% at curve completion, ride 30% into Raydium.

---

## 📊 Example Trades

### Example 1: Perfect Trade

```
Token: $PEPE

Discovery:
- Found at 12% curve
- 45 buyers, 38 holders (84% retention)
- Momentum: 1.8× (accelerating)
- Age: 8 minutes

Entry:
- Position: $20 at 12% curve
- Price: $0.000015
- Tokens: 1,333,333

Progress:
- 15 min: 25% curve (+108% PnL)
- 30 min: 45% curve (+250% PnL)
- 45 min: 68% curve (+453% PnL)

Exits:
- At 50%: Sell $6 → +$21 profit
- At 70%: Sell $8 → +$36 profit
- Trail $6: Exit at 85% → +$30 profit

Total: +$87 profit on $20 entry = +435% ROI
Time: 50 minutes
```

### Example 2: Stop Loss Hit

```
Token: $BONK

Discovery:
- Found at 18% curve
- 67 buyers, 52 holders (78% retention)
- Momentum: 1.5×
- Age: 12 minutes

Entry:
- Position: $15 at 18% curve
- Price: $0.000025

Problem:
- Momentum stalls at 22% curve
- Buyers slow down
- Price starts declining

Exit:
- Stop loss at -15%
- Sell at 19% curve (backslid)
- Loss: -$2.25

Result: -15% loss
Time: 8 minutes
Why: Early buyers took profit, momentum died
```

### Example 3: Late Entry (Avoided)

```
Token: $DOGE

Discovery:
- Found at 75% curve
- 234 buyers, 189 holders
- Momentum: 0.9× (declining!)

Decision: SKIP
- Too late (75% curve)
- Declining momentum
- High risk of graduation dump

Result: Token graduated at 100%, dumped -40% on Raydium
Saved: $15 (avoided loss)
```

---

## 🎓 Advanced Techniques

### 1. Wallet Clustering

Track wallets that consistently enter winning Pump.fun tokens early:

```python
# Track profitable wallets
smart_wallets = {}

for token in winning_tokens:
    early_buyers = get_buyers_before_20pct_curve(token)
    for wallet in early_buyers:
        smart_wallets[wallet] = smart_wallets.get(wallet, 0) + 1

# Find wallets that hit 5+ winners
top_wallets = {w: count for w, count in smart_wallets.items() if count >= 5}

# Monitor these wallets
for new_token in pump_stream:
    early_buyers = get_buyers(new_token)
    smart_count = sum(1 for buyer in early_buyers if buyer in top_wallets)
    
    if smart_count >= 3:
        print("🚨 SMART MONEY SIGNAL: 3+ smart wallets entered!")
```

### 2. Curve Velocity

Track how fast the curve is progressing:

```python
# Measure curve velocity
progress_5min_ago = get_curve_progress(token, minutes_ago=5)
progress_now = get_curve_progress(token, minutes_ago=0)

velocity = (progress_now - progress_5min_ago) / 5.0  # % per minute

if velocity > 2.0:
    print("🔥 FAST CURVE: {velocity:.1f}% per minute")
    # Enter larger position (high momentum)
elif velocity < 0.5:
    print("🐌 SLOW CURVE: {velocity:.1f}% per minute")
    # Skip or enter smaller position
```

### 3. Holder Clustering

Analyze holder concentration:

```python
# Get top holders
holders = get_token_holders(token)
top_10_pct = sum(h['percentage'] for h in holders[:10])

if top_10_pct > 40:
    print("⚠️ HIGH CONCENTRATION: Top 10 hold {top_10_pct}%")
    # Reduce position size
elif top_10_pct < 25:
    print("✅ GOOD DISTRIBUTION: Top 10 hold {top_10_pct}%")
    # Normal position size
```

### 4. Multi-Token Portfolio

Don't put all eggs in one basket:

```
Strategy: Hold 3-5 Pump.fun tokens simultaneously

Example with $50 bankroll:
- Token A: $12 (15% curve, just entered)
- Token B: $10 (35% curve, holding for 50%)
- Token C: $8  (55% curve, will exit at 70%)
- Cash: $20 (ready for next opportunity)

This spreads risk across multiple curves!
```

---

## ⚠️ Common Mistakes

### 1. Entering Too Early (<5%)
```
Problem: Not enough validation, might be a dud
Solution: Wait for 30+ buyers and >50% retention
```

### 2. Entering Too Late (>70%)
```
Problem: Near graduation, limited upside
Solution: Skip or very small position only
```

### 3. Holding Through Graduation
```
Problem: Extreme volatility, often dumps
Solution: Exit 70%+ before 100%, trail remainder
```

### 4. Not Setting Stops
```
Problem: Bonding curve can reverse quickly
Solution: Always use -15% stop loss
```

### 5. FOMO on Fast Curves
```
Problem: Fast progress might be bots/snipers
Solution: Check holder retention, not just speed
```

### 6. Ignoring Momentum
```
Problem: Stalled curve = death spiral
Solution: Exit if momentum turns negative
```

---

## 🔧 Configuration

Update your `config.yaml`:

```yaml
# Pump.fun specific settings
pumpfun:
  # Curve progress thresholds
  min_progress_pct: 10          # Don't enter below 10%
  max_progress_pct: 70          # Don't enter above 70%
  sweet_spot_min: 10            # Sweet spot start
  sweet_spot_max: 40            # Sweet spot end
  
  # Buyer requirements
  min_buyers: 30                # Minimum unique buyers
  ideal_buyers_min: 50          # Ideal minimum
  ideal_buyers_max: 200         # Ideal maximum
  
  # Retention requirements
  min_retention_pct: 50         # Minimum holder retention
  ideal_retention_pct: 60       # Ideal retention
  
  # Momentum requirements
  min_momentum: 1.0             # Minimum buyer momentum
  ideal_momentum: 1.5           # Ideal momentum (accelerating)
  
  # Position sizing
  position_pct_by_curve:
    10-30: 0.40                 # 40% of bankroll (aggressive)
    30-50: 0.30                 # 30% of bankroll (moderate)
    50-70: 0.20                 # 20% of bankroll (conservative)
  
  # Exits
  scale_out_1_curve: 50         # First exit at 50% curve
  scale_out_1_pct: 0.30         # Sell 30%
  scale_out_2_curve: 70         # Second exit at 70%
  scale_out_2_pct: 0.40         # Sell 40%
  trail_remaining: 0.30         # Trail 30%
  
  # Risk management
  stop_loss_pct: 0.15           # -15% stop
  time_stop_minutes: 60         # Exit if stalled 60 min
  graduation_exit_pct: 0.70     # Exit 70% at graduation
```

---

## 📊 Performance Expectations

### Conservative (Safe Entries Only):
```
Entry range: 10-30% curve
Exit: 50-70% curve
Win rate: 60-70%
Avg win: +250%
Avg loss: -12%
Expected ROI: +40-60% per week
```

### Aggressive (All Good Signals):
```
Entry range: 10-50% curve
Exit: Ride to graduation
Win rate: 45-55%
Avg win: +400%
Avg loss: -15%
Expected ROI: +60-100% per week
```

### Reality Check:
- Not all tokens reach graduation
- Many stall at 30-50% curve
- Bonding curve has no rug risk, but momentum risk
- Always use stop losses!

---

## 🚀 Quick Start Checklist

- [ ] Updated `.env` with HELIUS_API_KEY
- [ ] Installed dependencies (`pip install -r requirements.txt`)
- [ ] Configured `config.yaml` for Pump.fun settings
- [ ] Tested Pump.fun client
- [ ] Ran scanner: `python scanner/pumpfun_scanner.py`
- [ ] Saw tokens being discovered
- [ ] Understood bonding curve phases
- [ ] Set up position sizing rules
- [ ] Configured exit strategy
- [ ] Ready to trade!

---

## 📚 Resources

- **Pump.fun Website:** https://pump.fun
- **Bonding Curve Calc:** https://pump.fun/calculator
- **Program ID:** `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`
- **Solscan Program:** https://solscan.io/account/6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P

---

**Remember: Pump.fun tokens are EARLIER than Raydium pools!**

**Earlier = Higher risk but MUCH higher reward!** 🚀

**Always use stop losses and position sizing!** 📊

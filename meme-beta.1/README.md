# 🚀 MEME-BETA.1 - QUICK START

## What's New in v2.0

✅ **50% Faster** - 10s polling vs 20s  
✅ **Regime-Aware Scoring** - Different algorithms for fresh vs young tokens  
✅ **8 New Features** - VolPulse, Buy/Sell ratio, holder growth, etc.  
✅ **Safety Gates** - Auto-skip mint/freeze authority, deployer sells  
✅ **Smart Cooldowns** - 8-minute per-mint cooldown  
✅ **Async Architecture** - Concurrent API calls  
✅ **Risk Assessment** - Every signal tagged with risk score  
✅ **Advanced Analytics** - Full feature storage for learning  

---

## 🎯 Quick Start

```powershell
cd C:\Users\k\projects\meme-beta.1
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt

# Edit .env with your API keys
notepad .env

# Test Discord
python -m scripts.test_post

# Run bot
python .\runner.py
```

---

## ⚙️ Configuration (.env)

**Your keys (already set):**
```env
HELIUS_API_KEY=956fff6b-12d4-4685-9683-9a7fc0150f75
DISCORD_WEBHOOK=https://discord.com/api/webhooks/...
DRY_RUN=0
```

**Regime settings:**
```env
FRESH_MAX_AGE=12        # Fresh regime ≤12 min
YOUNG_MAX_AGE=30        # Young regime 12-30 min
MIN_SCORE_FRESH=40      # Min score for fresh
MIN_SCORE_YOUNG=45      # Min score for young
```

**Safety:**
```env
SKIP_MINT_AUTHORITY=1    # Auto-reject if mint auth active
SKIP_FREEZE_AUTHORITY=1  # Auto-reject if freeze auth active
FDV_LIQ_MAX=300         # Max FDV/Liq ratio
```

---

## 📊 Regime-Aware Scoring

### FRESH (≤ 12 min)
Optimized for catching early momentum:
- 35% VolPulse (15m volume vs liquidity)
- 25% Liquidity
- 20% Buy/Sell Ratio
- 10% Safety (FDV/Liq)
- 10% Holder Growth

### YOUNG (12-30 min)
Optimized for sustained growth:
- 30% Vol24h/Liq
- 25% Liquidity
- 15% Buy/Sell Ratio
- 15% Holder Growth
- 15% Safety

---

## 🛡️ Safety Features

**Auto-Reject if:**
- Mint authority active (can mint more)
- Freeze authority active (can freeze trading)
- Deployer sold > 1% in last 30min
- Top 5 holders own > 40%
- FDV/Liq > 300×

**Risk Flags Shown:**
- ✅ LP Locked/Burned
- ⚠️ LP Unlocked
- 🔴 Active Authorities
- ⚠️ Deployer Activity

---

## 📱 Discord Format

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

---

## 🔍 Key Differences vs Beta

| Feature | Beta | Beta.1 |
|---------|------|--------|
| Polling | 20s | 10s |
| Scoring | Static | Regime-aware |
| Features | 4 | 12 |
| Safety | Basic | Advanced |
| Cooldown | 10min | 8min |
| Database | Simple | Normalized |
| Analytics | Basic | Advanced |
| Risk Score | No | Yes |

---

## 📈 Analytics Commands

**Update outcomes:**
```powershell
python -m scripts.update_outcomes
```

**View analytics:**
```powershell
python -m scripts.analytics
```

Shows:
- Win rate by regime
- Score calibration
- Recent signals

---

## 🎯 Testing

```powershell
# Test Discord
python -m scripts.test_post

# Should show:
# - Regime indicator (🔥 FRESH)
# - Enhanced metrics
# - Risk assessment
# - Working Axiom link
```

---

## 💡 Tips

1. **Run side-by-side** with beta for 24h to compare
2. **Watch regime performance** - FRESH vs YOUNG
3. **Check risk scores** - higher risk = be cautious
4. **Use analytics** to learn what works
5. **Adjust thresholds** based on results

---

## 📊 Expected Output

```
[Tick] Got 100 Raydium signatures
  ✗ ABC rejected: LOW_LIQ_$800
  ✗ XYZ score 38 < 40 (FRESH)
  ✅ POSTED: WOOF score=72 regime=FRESH risk=15 (sid=1)
[Summary] Checked 12 mints, posted 1
```

---

## 🚀 You're Ready!

**To start:**
1. Make sure .env has your keys
2. Run: `python .\runner.py`
3. Watch for posts in Discord
4. Check analytics after a few hours

**The bot will:**
- Poll every 10 seconds
- Use regime-specific scoring
- Check safety gates
- Post high-quality signals
- Track outcomes for learning

---

**Read UPGRADE_GUIDE.md for full details!**

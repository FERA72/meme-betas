# ⚡ QUICK REFERENCE CARD

## 🚀 Essential Commands

```powershell
# Activate virtual environment (always do this first!)
.\.venv\Scripts\Activate

# Run the live bot
python .\runner.py

# Quick burst scan (instant results)
python -m scripts.scan_recent --limit 200 --min-score 40 --max-posts 3

# Test Discord webhook
python -m scripts.test_post

# Test Helius API
python -m scripts.test_helius

# Update paper trading results
python -m scripts.update_outcomes

# Stop bot
Ctrl+C
```

---

## ⚙️ Common .env Settings

```env
# MUST REPLACE THESE!
HELIUS_API_KEY=your_helius_key_here
DISCORD_WEBHOOK=your_discord_webhook_here

# Testing vs Live
DRY_RUN=1          # 1=test mode (print only), 0=live (post to Discord)

# Main gates
MIN_SCORE=50       # Minimum score to post (0-100)
MAX_AGE_MIN=5      # Max age in minutes
MIN_LIQ_USD=15000  # Minimum liquidity
MIN_MCAP_USD=100000 # Minimum market cap

# Fresh coin grace (IMPORTANT!)
FRESH_GRACE_MIN=2       # Under 2 min = easier gates
FRESH_LIQ_FACTOR=0.6    # 60% of normal liq threshold

# De-dupe
SCORE_REPOST_BUMP=10    # Must improve by 10+ to repost
```

---

## 🎯 Testing Workflow

```powershell
# 1. Activate venv
.\.venv\Scripts\Activate

# 2. Make sure DRY_RUN=1 in .env
notepad .env

# 3. Test Helius
python -m scripts.test_helius

# 4. Test Discord
python -m scripts.test_post

# 5. Run burst scan
python -m scripts.scan_recent --limit 200 --min-score 30 --max-posts 3

# 6. Start live bot (watch console)
python .\runner.py
```

---

## 🔴 Going Live

```powershell
# 1. Open .env
notepad .env

# 2. Change this line:
DRY_RUN=0

# 3. Save file

# 4. Run bot
python .\runner.py

# Now it posts to Discord!
```

---

## 📊 Scoring Cheat Sheet

**Liquidity (0-40 pts)**
- $0 = 0 pts
- $80k+ = 40 pts

**Market Cap (0-25 pts)**
- Under $100k = 0-5 pts
- $100k-$2.5M = 5-25 pts (sweet spot)
- Over $2.5M = penalty

**Age (0-25 pts)**
- 0 min = 25 pts
- 5 min = 0 pts

**FDV/Liq Ratio (0-10 pts)**
- Under 20 = 10 pts
- 20-40 = 6 pts
- 40-60 = 3 pts
- Over 60 = 0 pts

---

## 🔧 If Nothing Posts

Lower thresholds temporarily:

```env
MIN_LIQ_USD=1000
MIN_MCAP_USD=0
MIN_SCORE=30
MAX_AGE_MIN=30
```

Then restore after testing.

---

## 🐛 Quick Fixes

**"401 Unauthorized"**
→ Wrong Helius key in .env

**Nothing to Discord**
→ DRY_RUN=1 in .env (change to 0)

**"ModuleNotFoundError"**
→ Run: `pip install -r requirements.txt`

**"ReadTimeout"**
→ Normal, bot auto-retries

**No fresh tokens**
→ Lower MIN_SCORE and MIN_LIQ temporarily

---

## 📁 Important Files

**.env** - Your settings & API keys  
**runner.py** - Main bot  
**freshbot.sqlite3** - Database (auto-created)  
**README.md** - Full docs  
**SETUP.md** - Setup guide  

---

## 🔐 Security Checklist

✅ Never commit .env to git  
✅ Never share Helius API key  
✅ Never share Discord webhook URL  
✅ Use DRY_RUN=1 for testing  
✅ Start with high thresholds  

---

## 💡 Pro Tips

✅ Lower gates for fresh tokens (< 2 min)  
✅ Use burst scans for instant testing  
✅ Monitor outcomes to learn patterns  
✅ Start conservative, adjust based on results  
✅ Let bot run continuously (don't restart constantly)  

---

## 📈 Studying Results

```powershell
# Update paper trading outcomes
python -m scripts.update_outcomes

# Open database to view
# Use any SQLite browser or VS Code extension
# File: freshbot.sqlite3
# Tables: signals, outcomes, posts, seen
```

---

## ⚡ One-Liner Setup

```powershell
python -m venv .venv; .\.venv\Scripts\Activate; pip install -r requirements.txt
```

Then edit .env with your keys.

---

## 🎯 Typical Console Output

```
[Runner] FreshBot started.
[Helius] loop started.
[Config] MIN_SCORE=50, MAX_AGE=5m, MIN_LIQ=$15,000
[tick] sigs=60 mints=42 fresh=6 liq_ok=3 score≥50=1 posted=1
[POSTED] WOOF score=72.3 liq=$23,100 age=1.2m (last=None) sid=1
```

**Explanation:**
- Found 60 transactions
- 42 unique token mints
- 6 were fresh (< 5 min)
- 3 passed liquidity filters
- 1 scored ≥ 50
- Posted WOOF with score 72.3

---

## 🔄 Daily Routine

**Morning:**
```powershell
cd C:\Users\k\projects\meme-beta
.\.venv\Scripts\Activate
python .\runner.py
```

**Evening:**
```powershell
python -m scripts.update_outcomes
# Check freshbot.sqlite3 for winners
```

**Weekly:**
- Review outcomes table
- Adjust MIN_SCORE/thresholds
- Study patterns that worked

---

## 📞 Getting Help

1. Check **SETUP.md** for setup issues
2. Check **README.md** for features/FAQ
3. Check **SUMMARY.md** for overview

---

**Print this page and keep it next to your keyboard! 📄**

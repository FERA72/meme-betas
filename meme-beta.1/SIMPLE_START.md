# 🚀 QUICK START - NO SCRIPT NEEDED

## Just run these commands:

```powershell
cd C:\Users\k\projects\meme-beta.1

# Activate environment
.\.venv\Scripts\Activate

# Install dependencies (if not done)
pip install -r requirements.txt

# Test Discord
python -m scripts.test_post

# Run the bot
python .\runner.py
```

That's it! No need for start.ps1 if it's giving errors.

---

## If you don't have .venv yet:

```powershell
cd C:\Users\k\projects\meme-beta.1
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
python .\runner.py
```

---

## What you'll see when it starts:

```
================================================================================
🚀 ADVANCED MEMEBOT v2.0
================================================================================
DRY_RUN: False
Poll Interval: 10s
Fresh Regime: ≤12m (min score: 40)
Young Regime: 12-30m (min score: 45)
Cooldown: 8m between reposts
Safety: SKIP mint auth, SKIP freeze auth
================================================================================

[Tick] Got 100 Raydium signatures
...
```

---

**Just use the manual commands - simpler and no PowerShell issues!**

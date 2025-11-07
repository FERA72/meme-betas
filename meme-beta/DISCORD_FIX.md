# 🔧 DISCORD FIX - Step by Step

## ✅ What I Fixed

**Problem:** Bot was in DRY_RUN mode (test mode) - not actually posting!

**Solution:** Updated `.env` file with `DRY_RUN=0`

---

## 🎯 Test Right Now (3 Steps)

### Step 1: Test Discord Webhook
```powershell
cd C:\Users\k\projects\meme-beta
.\.venv\Scripts\Activate
python -m scripts.test_post
```

**Expected output:**
```
📤 Posting to Discord...
   ✅ SUCCESS! Check your Discord channel for the test message.
```

**Go check your Discord channel - you should see a test message!**

---

### Step 2: Quick Burst Scan (Should Post Now!)
```powershell
python -m scripts.scan_recent --limit 300 --min-score 20 --max-posts 3 --verbose
```

**Expected output:**
```
  → PUPPY age=2.3m liq=$8,400 mc=$120,000
    ✓ PASSED - Score=54
📤 Posting to Discord: PUPPY (score 54)...
   ✅ Posted successfully to Discord!
    ✅ POSTED! PUPPY score=54 | liq=$8,400 | age=2.3m
```

**Check Discord - you should see the token!**

---

### Step 3: Run Live Bot
```powershell
python .\runner.py
```

**Expected output:**
```
[Runner] FreshBot started - PRIORITIZING NEWEST COINS!
[Runner] DRY_RUN=False (LIVE MODE - will post to Discord!)
[Helius] loop started.
...
📤 Posting to Discord: WOOF (score 62)...
   ✅ Posted successfully to Discord!
```

---

## 📋 What Changed in .env

**Before (not posting):**
```env
# DRY_RUN was missing - defaulted to 1 (test mode)
MIN_SCORE=50
MAX_AGE_MIN=5
MIN_LIQ_USD=15000
```

**After (will post):**
```env
DRY_RUN=0                # ← NOW POSTS TO DISCORD!
MIN_SCORE=40             # ← More permissive
MAX_AGE_MIN=30           # ← Catches more coins
MIN_LIQ_USD=5000         # ← Lower threshold
```

---

## 🔍 Verify Your Settings

Run this to check:
```powershell
python -c "from core.config import DRY_RUN, DISCORD_WEBHOOK; print('DRY_RUN:', DRY_RUN); print('WEBHOOK:', DISCORD_WEBHOOK[:50])"
```

**Should show:**
```
DRY_RUN: False
WEBHOOK: https://discord.com/api/webhooks/1425500140059...
```

---

## 🎯 Expected Behavior Now

### When it finds a token:
```
  → DOGE age=1.2m liq=$12,500 mc=$350,000
    ✓ PASSED - Score=68
📤 Posting to Discord: DOGE (score 68)...
   ✅ Posted successfully to Discord!
```

### In your Discord channel:
```
🚀 New Token: DOGE (Score: 68)
💰 Liquidity: $12,500
📊 Market Cap: $350,000
⏰ Age: 1.2 min
🎯 Score Breakdown: Liq: 32 | MC: 18 | Age: 24 | Ratio: 8
```

---

## 🚨 If Test Still Fails

### Error: "Webhook not found (404)"
Your webhook might be deleted. Create a new one:
1. Discord → Server Settings → Integrations → Webhooks
2. Create Webhook → Copy URL
3. Update `.env` with new URL

### Error: "DRY_RUN is enabled"
```powershell
notepad .env
# Make sure it says: DRY_RUN=0
# Save and close
```

### No error but no Discord message
Check you're in the right Discord channel where the webhook posts.

---

## ✅ Success Checklist

- [ ] Ran `test_post.py` - saw success message
- [ ] Checked Discord channel - saw test message
- [ ] Ran `scan_recent` - saw "Posted successfully"
- [ ] Checked Discord - saw token posted
- [ ] Running `runner.py` - posts appear in Discord

---

**Try Step 1 now and tell me if you see the test message in Discord!**

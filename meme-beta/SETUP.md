# 🚀 SETUP GUIDE - Step by Step

Follow these steps **EXACTLY** to get your bot running.

---

## Step 1: Open PowerShell in the project folder

**Option A - From File Explorer:**
1. Open `C:\Users\k\projects\meme-beta` in File Explorer
2. Click the address bar at top
3. Type `powershell` and press Enter

**Option B - From Start Menu:**
1. Press `Win + R`
2. Type: `powershell`
3. Press Enter
4. Type: `cd C:\Users\k\projects\meme-beta`
5. Press Enter

---

## Step 2: Create Python virtual environment

Copy and paste these commands one by one:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\Activate
```

You should see `(.venv)` appear at the start of your prompt.

```powershell
pip install -r requirements.txt
```

Wait for packages to install (should take 10-30 seconds).

---

## Step 3: Get your API keys

### Get Helius API Key:
1. Go to https://helius.dev
2. Sign up / Log in
3. Click "Dashboard"
4. Click "API Keys"
5. Copy your API key (looks like: `de3f4921-4cb3-4e7a-9a22-8edcbff2370b`)

### Get Discord Webhook:
1. Open Discord
2. Go to the channel where you want posts
3. Click the gear icon (⚙️) next to channel name
4. Click "Integrations" on the left
5. Click "Webhooks"
6. Click "New Webhook" or "Create Webhook"
7. Give it a name (e.g., "FreshBot")
8. Click "Copy Webhook URL"
9. The URL looks like: `https://discord.com/api/webhooks/1234567890/abcdefg...`

---

## Step 4: Configure .env file

1. Open `.env` file in Notepad:
   ```powershell
   notepad .env
   ```

2. Find these lines:
   ```env
   HELIUS_API_KEY=REPLACE_ME_WITH_YOUR_HELIUS_KEY
   DISCORD_WEBHOOK=REPLACE_ME_WITH_YOUR_DISCORD_WEBHOOK_URL
   ```

3. Replace with your actual values (NO quotes, NO spaces):
   ```env
   HELIUS_API_KEY=de3f4921-4cb3-4e7a-9a22-8edcbff2370b
   DISCORD_WEBHOOK=https://discord.com/api/webhooks/1234567890/abcdefg...
   ```

4. Make sure `DRY_RUN=1` for testing (change to 0 later to actually post)

5. Save the file (Ctrl+S) and close Notepad

---

## Step 5: Test everything

### Test #1 - Check config loads
```powershell
python -c "from core.config import HELIUS_API_KEY, DISCORD_WEBHOOK; print('Keys loaded OK')"
```
Should print: `Keys loaded OK`

### Test #2 - Test Helius API
```powershell
python -m scripts.test_helius
```
Should show:
```
Health: 200 {"jsonrpc":"2.0","result":"ok","id":1}
Recent Raydium sigs: 10
✓ Helius API working correctly
```

### Test #3 - Test Discord webhook
```powershell
python -m scripts.test_post
```

**If DRY_RUN=1:**
- You'll see `[DRY] Would post: {...}`
- This is correct for testing

**If DRY_RUN=0:**
- You'll see `HTTP 204 (success)`
- Check your Discord channel for the test message

---

## Step 6: Get instant results (optional)

Run a quick scan to post 3 tokens immediately:

```powershell
python -m scripts.scan_recent --limit 200 --min-score 40 --max-posts 3 --verbose
```

This tests the whole pipeline end-to-end.

**If nothing posts:**
- This is normal if no fresh tokens meet filters
- The bot is working; markets are just slow

**To force some results for testing:**
1. Open `.env` in notepad
2. Change these lines:
   ```env
   MIN_LIQ_USD=1000
   MIN_MCAP_USD=0
   MIN_SCORE=30
   MAX_AGE_MIN=30
   ```
3. Save and run scan again

---

## Step 7: Run the live bot

Start continuous monitoring:

```powershell
python .\runner.py
```

You'll see:
```
[Runner] FreshBot started.
[Runner] DRY_RUN=True (set to 0 in .env to actually post)
[Helius] loop started.
[Config] MIN_SCORE=50, MAX_AGE=5m, MIN_LIQ=$15,000
[tick] sigs=60 mints=42 fresh=6 liq_ok=3 score≥50=1 posted=1
```

**To stop the bot:** Press `Ctrl+C`

---

## Step 8: Go live (when ready)

1. Open `.env`:
   ```powershell
   notepad .env
   ```

2. Change:
   ```env
   DRY_RUN=0
   ```

3. Save

4. Run bot:
   ```powershell
   python .\runner.py
   ```

Now it will actually post to Discord!

---

## Common Issues & Fixes

### ❌ "HELIUS_API_KEY" error
- You didn't replace `REPLACE_ME_WITH_YOUR_HELIUS_KEY` in `.env`
- Open `.env` and paste your real key

### ❌ "401 Unauthorized"
- Your Helius key is wrong
- Go to https://helius.dev dashboard and copy the correct key

### ❌ Nothing posts to Discord
- `DRY_RUN=1` in `.env` → Change to `DRY_RUN=0`
- No fresh tokens match filters → Lower thresholds temporarily (see Step 6)

### ❌ "ModuleNotFoundError: No module named 'requests'"
- Virtual environment not activated
- Run: `.\.venv\Scripts\Activate`
- Run: `pip install -r requirements.txt`

### ❌ Bot crashes with timeout error
- Normal on free Helius tier
- Bot auto-retries - just let it keep running

---

## Quick Commands Reference

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate

# Run live bot
python .\runner.py

# Burst scan (instant results)
python -m scripts.scan_recent --limit 200 --min-score 40 --max-posts 3

# Test Discord
python -m scripts.test_post

# Test Helius
python -m scripts.test_helius

# Update paper trading results
python -m scripts.update_outcomes

# Stop bot
Ctrl+C
```

---

## Next Steps After Setup

1. ✅ Let bot run for a few hours
2. ✅ Check what gets posted
3. ✅ Adjust thresholds in `.env` based on quality
4. ✅ Run `python -m scripts.update_outcomes` to see returns
5. ✅ Look at `freshbot.sqlite3` database to study patterns

---

## Need Help?

Check `README.md` for:
- Full configuration options
- How scoring works
- Database schema
- FAQ

---

**You're all set! 🎉 Let the bot find gems for you. 💎**

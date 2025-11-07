# FreshBot - Solana Memecoin Signal Bot

🤖 Automated bot that monitors new Solana tokens on Raydium and posts high-quality signals to Discord.

## Features

✅ **Real-time monitoring** - Watches Raydium AMM for new token launches via Helius RPC  
✅ **Smart scoring** - Multi-factor algorithm scores tokens 0-100 based on liquidity, market cap, age, and ratios  
✅ **Fresh coin grace** - Lower thresholds for brand new tokens (< 2 min) so you don't miss launches  
✅ **De-duplication** - Only re-posts if score improves by 10+ points (configurable)  
✅ **Analytics** - Records full market snapshots (price, volume, tx counts) to SQLite database  
✅ **Paper trading** - Track outcomes at 5m/15m/60m intervals to study what works  

---

## 🚀 Quick Start

### 1. Install Python dependencies

```powershell
cd C:\Users\k\projects\meme-beta
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
```

### 2. Configure your API keys

Open `.env` file and **REPLACE** these values:

```env
HELIUS_API_KEY=REPLACE_ME_WITH_YOUR_HELIUS_KEY
DISCORD_WEBHOOK=REPLACE_ME_WITH_YOUR_DISCORD_WEBHOOK_URL
```

**Where to get these:**
- **Helius API Key**: Go to https://helius.dev → Dashboard → API Keys → Copy your key
- **Discord Webhook**: Discord Server → Channel Settings → Integrations → Webhooks → Create Webhook → Copy URL

### 3. Test your setup

Test Discord webhook:
```powershell
python -m scripts.test_post
```

Test Helius API:
```powershell
python -m scripts.test_helius
```

### 4. Get instant results (burst scan)

Scan recent Raydium activity and post up to 3 tokens right now:
```powershell
python -m scripts.scan_recent --limit 200 --min-score 40 --max-posts 3 --verbose
```

### 5. Run the live bot

Start continuous monitoring:
```powershell
python .\runner.py
```

---

## ⚙️ Configuration (.env file)

### Basic Settings
```env
DRY_RUN=1                  # Set to 0 to actually post to Discord (1 = testing mode)
MAX_AGE_MIN=5              # Only consider tokens younger than 5 minutes
MIN_SCORE=50               # Minimum score required to post (0-100 scale)
POLL_SECONDS=20            # How often to check for new transactions
```

### Quality Filters
```env
MIN_LIQ_USD=15000          # Minimum liquidity in USD
MIN_MCAP_USD=100000        # Minimum market cap in USD
FDV_LIQ_MAX=80             # Max FDV/Liquidity ratio (higher = more rug risk)
```

### Fresh Coin Grace Periods
```env
FRESH_GRACE_MIN=2          # Tokens under 2 min get easier gates
FRESH_LIQ_FACTOR=0.6       # Use 60% of MIN_LIQ_USD for fresh tokens
SUPER_FRESH_MIN=1          # Tokens under 1 min get super easy gates
SUPER_FRESH_FACTOR=0.4     # Use 40% of MIN_LIQ_USD for super fresh tokens
```

### De-duplication
```env
SCORE_REPOST_BUMP=10       # Score must improve by 10+ to repost same token
```

---

## 📊 How Scoring Works

Tokens are scored 0-100 based on:

### Liquidity (0-40 points)
- 0 points at $0
- 40 points at $80,000+
- Linear scaling in between

### Market Cap (0-25 points)
- 0-5 points: Under $100k (proportional)
- 5-25 points: $100k - $2.5M (sweet spot)
- Penalty: Above $2.5M (too high FDV)

### Age (0-25 points)
- 25 points at 0 minutes old
- 0 points at MAX_AGE_MIN
- Newer = better

### FDV/Liquidity Ratio (0-10 points)
- 10 points: Ratio < 20 (very healthy)
- 6 points: Ratio 20-40
- 3 points: Ratio 40-60
- 0 points: Ratio > 60 (rug risk)

**Example:** A token with $20k liq, $500k MC, 1.5 min old, ratio of 25 would score ~68 points.

---

## 🗂️ Project Structure

```
meme-beta/
├── .env                    # Configuration (API keys, settings)
├── requirements.txt        # Python dependencies
├── runner.py              # Main bot (continuous monitoring)
├── freshbot.sqlite3       # Database (auto-created)
│
├── core/                  # Core modules
│   ├── config.py          # Load settings from .env
│   ├── helius.py          # Helius RPC API client
│   ├── extract.py         # Extract mints from transactions
│   ├── market.py          # DexScreener API client
│   ├── filters.py         # Quality filter rules
│   ├── scoring.py         # Scoring algorithm
│   ├── notifier.py        # Discord webhook poster
│   ├── store.py           # SQLite database (tracking & analytics)
│   └── analytics.py       # Market snapshots & outcomes
│
└── scripts/               # Utility scripts
    ├── scan_recent.py     # Burst scan for instant results
    ├── test_post.py       # Test Discord webhook
    ├── test_helius.py     # Test Helius API
    └── update_outcomes.py # Update paper trading results
```

---

## 🎯 Usage Examples

### Testing Mode (DRY_RUN=1)
Bot will print embeds to console instead of posting:
```powershell
# In .env set: DRY_RUN=1
python .\runner.py
```

### Live Mode (actually post to Discord)
```powershell
# In .env set: DRY_RUN=0
python .\runner.py
```

### Quick burst with lower thresholds (testing)
```powershell
python -m scripts.scan_recent --limit 200 --min-score 30 --max-posts 5 --verbose
```

### Update paper trading results
```powershell
python -m scripts.update_outcomes
```
This updates 5m/15m/60m returns for all signals from the last 12 hours.

---

## 📈 Database Schema

All data is stored in `freshbot.sqlite3`:

### `seen` table
Tracks processed transaction signatures to avoid reprocessing.

### `posts` table
Tracks posted tokens with their scores (for de-duplication).

### `signals` table
Full market snapshot at post time:
- Price, liquidity, FDV, age
- Transaction counts (m5, m15, h1)
- Volume data
- Score breakdown

### `outcomes` table
Paper trading results:
- signal_id → links to signals table
- horizon → '5m', '15m', '60m'
- t0_price → price when posted
- price_now → current price
- ret_pct → return percentage

---

## 🔧 Troubleshooting

### "401 Unauthorized" from Helius
- Check that you replaced `REPLACE_ME_WITH_YOUR_HELIUS_KEY` in `.env` with your actual key
- Verify key at https://helius.dev dashboard

### Nothing posting to Discord
- Make sure `DRY_RUN=0` in `.env`
- Check webhook URL is correct (should start with `https://discord.com/api/webhooks/`)
- Run `python -m scripts.test_post` to verify webhook

### Bot shows [tick] but no posts
- This is normal if no fresh tokens meet your filters
- Lower thresholds temporarily to test:
  ```env
  MIN_LIQ_USD=1000
  MIN_MCAP_USD=0
  MIN_SCORE=40
  MAX_AGE_MIN=30
  ```
- Run burst scan to get immediate results: `python -m scripts.scan_recent --min-score 30 --max-posts 3`

### "ReadTimeout" errors
- Normal on free Helius tier during high traffic
- Bot will retry automatically
- Consider upgrading Helius plan for higher rate limits

---

## 🎓 Understanding the Output

### Live bot console output
```
[Helius] loop started.
[Config] MIN_SCORE=50, MAX_AGE=5m, MIN_LIQ=$15,000
[tick] sigs=60 mints=42 fresh=6 liq_ok=3 score≥50=1 posted=1
[POSTED] WOOF score=72.3 liq=$23,100 age=1.2m (last=None) sid=1
```

**Explanation:**
- `sigs=60` → Checked 60 Raydium transactions
- `mints=42` → Found 42 unique token mints
- `fresh=6` → 6 were under MAX_AGE_MIN
- `liq_ok=3` → 3 passed liquidity/mcap filters
- `score≥50=1` → 1 scored 50 or higher
- `posted=1` → Posted 1 to Discord
- `sid=1` → Signal ID in database

---

## 🔐 Security Notes

- **Never commit `.env` file** - It contains your API keys
- **Use a dedicated Discord channel** - Bot will post frequently during busy times
- **Start with DRY_RUN=1** - Test settings before going live
- **Keep Helius key private** - Don't share in screenshots or logs

---

## 🚦 Next Steps

### After you have good signals:

1. **Study the data** - Look at `signals` and `outcomes` tables to see which patterns win
2. **Adjust thresholds** - Fine-tune MIN_SCORE, MIN_LIQ_USD, etc. based on results
3. **Add more filters** - Consider top holders, dev wallets, LP lock status (requires additional APIs)
4. **Paper trade rules** - Define entry/exit rules and track them in outcomes
5. **Real trading** (⚠️ high risk) - Only after extensive testing with fake money

---

## 📝 Tips for Success

✅ **Start conservative** - High MIN_SCORE (50+), high MIN_LIQ_USD ($15k+)  
✅ **Use burst scans** - Test filters quickly with `scan_recent.py`  
✅ **Monitor outcomes** - Run `update_outcomes.py` daily to see what worked  
✅ **Adjust for market** - In slow times, lower thresholds; in busy times, raise them  
✅ **Fresh grace is key** - Don't miss launches by requiring full liquidity immediately  
✅ **De-dupe prevents spam** - Only reposts if score improves significantly  

---

## ❓ FAQ

**Q: How often does the bot check for new tokens?**  
A: Every 20 seconds by default (configurable via `POLL_SECONDS`).

**Q: Can I run multiple bots with different settings?**  
A: Yes! Copy the folder and use different `.env` files.

**Q: Does this auto-trade?**  
A: No, it only posts signals. You trade manually (or build your own trading logic).

**Q: What's the difference between runner.py and scan_recent.py?**  
A: `runner.py` runs continuously, `scan_recent.py` does one quick scan and exits.

**Q: Can I use a different DEX besides Raydium?**  
A: Code watches Raydium specifically. To add others, modify `core/helius.py` to track different program IDs.

**Q: Is this profitable?**  
A: Signals are only helpful if YOU have a good strategy. Test extensively before risking real money.

---

## 📜 License

This is provided as-is for educational purposes. Use at your own risk.  
Trading cryptocurrencies carries significant risk. Never invest more than you can afford to lose.

---

## 🙏 Credits

Built with:
- **Helius** - Solana RPC and transaction data
- **DexScreener** - Token market data and pair information
- **Discord** - Webhook notifications

---

**Good luck finding the next gem! 💎🚀**

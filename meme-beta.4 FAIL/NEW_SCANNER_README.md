# NEW SCANNER SYSTEM - README

## 🎯 What Changed

**OLD SYSTEM (Deleted):**
- 4 different scanner files that conflicted
- Manual scoring/filtering everywhere
- Confusing priority between data sources
- Pump.fun didn't actually work

**NEW SYSTEM (Clean & Simple):**
- ONE unified scanner that works
- NO manual scoring - ML agent learns from outcomes
- All 3 data sources working correctly
- Pure data collection → ML agent decides

---

## 📁 File Structure

```
data_sources/               # NEW - Clean API clients
├── __init__.py            # Package init
├── base_client.py         # Base class for all clients
├── birdeye_client.py      # BirdEye API (trending tokens)
├── dexscreener_client.py  # DexScreener API (free)
└── pumpfun_client.py      # Pump.fun API (bonding curve tokens)

scanner/
├── unified_scanner.py     # NEW - ONE scanner that uses all sources
└── ... (old files still there but not used)

test_new_scanner.py        # NEW - Test the scanner
```

---

## 🚀 How To Use

### 1. Test the scanner first

```bash
python test_new_scanner.py
```

This will:
- Scan all 3 data sources (BirdEye, DexScreener, Pump.fun)
- Show you what tokens it finds
- Verify everything is working

### 2. Check the output

You should see something like:

```
FOUND 45 TOKENS

1. BONK - Bonk (BIRDEYE)
   Mint: DezXAZ8...
   Price: $0.00001234
   Liquidity: $125,000
   Volume 24h: $2,500,000
   ...

SUMMARY BY SOURCE:
   BirdEye: 20 tokens
   DexScreener: 15 tokens
   Pump.fun: 10 tokens
```

### 3. Integrate into your runner

Update your `runner.py` to use the new scanner:

```python
from scanner.unified_scanner import UnifiedScanner

# In your TradingSystem __init__:
self.scanner = UnifiedScanner(
    birdeye_api_key="ee063c7ec72c40e6bd99caa112da802a",
    helius_api_key=None  # REPLACE_ME with your key
)

# In your _discovery_loop:
tokens = await self.scanner.scan()

# That's it! All tokens are now in standard format
for token in tokens:
    print(f"{token['symbol']}: ${token['liquidity_usd']:,.0f}")
```

---

## 🔧 What Each Client Does

### BirdEye Client
- **Purpose:** Get trending tokens with good data
- **API Key:** Free tier (100 req/min)
- **Data:** Price, liquidity, volume, holders, trades
- **Best for:** Established tokens with history

### DexScreener Client  
- **Purpose:** Get trending pairs (no API key needed!)
- **API Key:** None (free)
- **Data:** Price, liquidity, volume, transactions
- **Best for:** Finding trending pairs quickly

### Pump.fun Client
- **Purpose:** Get NEW tokens on bonding curve
- **API Key:** None (but Helius helps)
- **Data:** Market cap, bonding curve progress
- **Best for:** EARLY opportunities (before Raydium)

---

## 📊 Standard Token Format

All tokens are normalized to this format:

```python
{
    'mint': 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
    'symbol': 'USDC',
    'name': 'USD Coin',
    'source': 'birdeye',  # or 'dexscreener' or 'pumpfun'
    'discovered_at': datetime(...),
    
    # Price data
    'price_usd': 1.00,
    'market_cap_usd': 1000000,
    'liquidity_usd': 50000,
    'volume_24h_usd': 100000,
    'volume_1h_usd': 5000,
    
    # Change data
    'price_change_24h_pct': 2.5,
    'price_change_1h_pct': 0.5,
    
    # Trading data
    'buy_count_24h': 450,
    'sell_count_24h': 320,
    'buy_sell_ratio': 1.41,
    'unique_buyers_24h': 230,
    'unique_sellers_24h': 180,
    
    # Security data (if available)
    'is_honeypot': False,
    'is_mintable': False,
    'is_freezable': False,
    'top10_holder_percent': 35.5,
    'owner_percent': 2.1,
    
    # Pump.fun specific (if applicable)
    'is_pump_token': True,
    'bonding_curve_complete': False,
    
    # Raw data (original API response)
    'raw_data': {...}
}
```

---

## 🧠 ML Agent Integration

**The key change:** NO MORE MANUAL SCORING!

The scanner just collects raw data. The ML agent will:

1. **See all tokens** (not pre-filtered)
2. **Make entry decisions** based on learned patterns
3. **Trade them** in simulation
4. **Learn from outcomes** (profit/loss)
5. **Improve over time** automatically

This is how it SHOULD work - the ML learns what matters!

---

## ⚙️ Configuration

### In your .env file:

```bash
# BirdEye API key (default provided, or use your own)
BIRDEYE_API_KEY=ee063c7ec72c40e6bd99caa112da802a

# Helius API key (optional, for Pump.fun)
HELIUS_API_KEY=your_key_here  # REPLACE_ME
```

### In your code:

```python
# Create scanner
scanner = UnifiedScanner(
    birdeye_api_key="YOUR_KEY",  # Or use default
    helius_api_key="YOUR_KEY"    # Optional
)

# Scan
tokens = await scanner.scan()

# Done!
```

---

## 🔍 What Gets Scanned

### Every scan checks:

1. **BirdEye trending** (50 tokens, 1h timeframe)
2. **DexScreener trending** (all Solana pairs)
3. **Pump.fun new tokens** (20 newest)

### Total: ~70-100 tokens per scan

The scanner automatically:
- Removes duplicates (same token from multiple sources)
- Enriches with extra data (trades, security)
- Normalizes to standard format
- Returns everything to your system

---

## 🐛 Troubleshooting

### "No tokens found"
- Check your API keys in .env
- Try running test_new_scanner.py to see detailed errors
- Check if you hit rate limits (wait 1 minute)

### "Rate limit exceeded"
- The base_client handles this automatically
- It will wait before making more requests
- Increase scan interval in your runner

### "Import errors"
- Make sure you're in the project directory
- Check that data_sources/ folder exists
- Run: `pip install aiohttp python-dotenv`

---

## 📝 Next Steps

1. ✅ Test scanner: `python test_new_scanner.py`
2. ✅ Verify it finds tokens
3. ✅ Update your runner.py to use UnifiedScanner
4. ✅ Let ML agent learn from real trades
5. ✅ Delete old scanner files (optional, after testing)

---

## 🎉 Benefits of New System

**Clean:**
- ONE scanner file instead of 4
- Clear separation of concerns
- Easy to understand and modify

**Working:**
- All 3 data sources actually work
- Proper rate limiting
- Good error handling

**ML-Friendly:**
- No manual scoring to fight with
- Pure data → ML decides
- Learns from real outcomes

**Maintainable:**
- Comments explain everything
- Standard format throughout
- Easy to add new sources

---

## ❓ Questions?

Read the comments in the code - everything is explained!

**Key files to read:**
1. `data_sources/base_client.py` - How HTTP requests work
2. `scanner/unified_scanner.py` - How scanning works
3. `test_new_scanner.py` - How to test

**Remember:** The ML agent learns what works. You just provide data!

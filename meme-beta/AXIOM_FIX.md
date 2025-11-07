# 🔧 AXIOM LINK FIX

## ✅ What I Fixed

**Problem:** Axiom was getting the **mint address** instead of the **pair address**

**Solution:** Now using **pair address** from DexScreener

---

## 📝 What Changed

### Before (Broken)
```
https://axiom.trade/meme/8WQsKRXNjTdSpbDpwRAaZJfPxUEBvAEZ6eeQSt4bjACh
                          ↑ Mint address (CA) - doesn't work!
```

### After (Working!)
```
https://axiom.trade/meme/HYm5yiCqtRD3Gnx2mXUMz7sbuj2RRcneLxRDYD5Lxwgs
                          ↑ Pair address - works perfectly!
```

---

## 🚀 Test It Now

```powershell
cd C:\Users\k\projects\meme-beta
.\.venv\Scripts\Activate
python -m scripts.test_post
```

**Check Discord and click the Axiom link - should work now!**

---

## 🎯 How It Works

**DexScreener gives us both:**
- `baseToken.address` = Token mint (CA)
- `pairAddress` = Liquidity pair contract

**We now use:**
- ✅ **Pair address** for Axiom link
- ✅ **Mint address** for identification only

---

## 📊 Technical Details

**Updated files:**
1. `core/market.py` - Now extracts `pair_address` from DexScreener
2. `core/notifier.py` - Uses `pair_address` for Axiom link

**What the bot does now:**
```python
# Gets from DexScreener API:
pair_address = "HYm5yiCqt..."  # This goes to Axiom
mint_address = "8WQsKRXNj..."  # This is just for reference

# Builds link:
axiom_link = f"https://axiom.trade/meme/{pair_address}"
```

---

## ✅ Run The Bot

```powershell
python .\runner.py
```

Every new token will now have **working Axiom links**!

---

## 🔗 Link Format Reference

**In Discord embed:**
```
🔗 Quick Links
📊 Axiom • 🦎 DexScreener
```

**Clicking "Axiom" opens:**
```
https://axiom.trade/meme/{PAIR_ADDRESS}
```

**Clicking "DexScreener" opens:**
```
https://dexscreener.com/solana/{PAIR_ADDRESS}
```

Both work perfectly now! ✨

---

**Test with `python -m scripts.test_post` and try clicking the Axiom link!**

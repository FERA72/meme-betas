# HOW_TO_INTEGRATE_NEW_SCANNER.md

# 🔧 How to Integrate New Scanner into runner.py

## Quick Steps

### 1. Update Import (Top of runner.py)

**REPLACE THIS:**
```python
from scanner.birdeye_scanner import BirdEyeScanner
```

**WITH THIS:**
```python
from scanner.unified_scanner import UnifiedScanner
```

---

### 2. Update __init__ Method

**FIND THIS (around line 50):**
```python
self.scanner = BirdEyeScanner()
```

**REPLACE WITH THIS:**
```python
# Get API keys from environment
import os
from dotenv import load_dotenv
load_dotenv()

self.scanner = UnifiedScanner(
    birdeye_api_key=os.getenv('BIRDEYE_API_KEY', 'ee063c7ec72c40e6bd99caa112da802a'),
    helius_api_key=os.getenv('HELIUS_API_KEY')  # Optional
)
```

---

### 3. That's It!

The new scanner returns the same format, so your `_discovery_loop` should work as-is:

```python
async def _discovery_loop(self):
    """Discover new tokens (NOW USING NEW SCANNER!)"""
    logger.info("🔍 Discovery loop started")
    
    while self.running:
        try:
            # This now scans ALL sources (BirdEye, DexScreener, Pump.fun)
            new_tokens = await self.scanner.scan()
            
            logger.info(f"📊 Scanner found {len(new_tokens)} tokens")
            
            # Add to watch list
            for token in new_tokens:
                mint = token['mint']
                if mint not in self.watching_tokens:
                    self.watching_tokens.add(mint)
                    # Store state for decision making
                    self.state_manager.update_state(mint, token)
                    symbol = token.get('symbol', 'UNKNOWN')
                    logger.info(f"👀 Now watching: {symbol} ({mint[:8]}...)")
            
            # Wait 30 seconds between scans
            await asyncio.sleep(30)
            
        except Exception as e:
            logger.error(f"Discovery error: {e}")
            await asyncio.sleep(60)
```

---

## ✅ Complete Integration Example

Here's a complete example of the changes:

```python
# runner.py (NEW VERSION)
import asyncio
import logging
from typing import Dict, List, Optional
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import os
from dotenv import load_dotenv
import argparse

# Add project to path
sys.path.append(str(Path(__file__).parent))

# Our modules - UPDATED IMPORT
from ml_agent.agent import MLAgent
from ml_agent.live_state import LiveStateManager
from sim_exec.simulator import ExecutionSimulator
from scanner.unified_scanner import UnifiedScanner  # NEW!

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class TradingSystem:
    """Trading system with NEW unified scanner"""
    
    def __init__(self, bankroll: float = 50.0, mode: str = "simulate"):
        """Initialize trading system"""
        self.bankroll = bankroll
        self.available_capital = bankroll
        self.mode = mode
        
        # Load environment variables
        load_dotenv()
        
        # Components - UPDATED SCANNER
        self.agent = MLAgent()
        self.state_manager = LiveStateManager()
        self.simulator = ExecutionSimulator()
        self.scanner = UnifiedScanner(
            birdeye_api_key=os.getenv('BIRDEYE_API_KEY', 'ee063c7ec72c40e6bd99caa112da802a'),
            helius_api_key=os.getenv('HELIUS_API_KEY')
        )
        
        # Active positions
        self.positions: Dict[str, Dict] = {}
        
        # Tokens being watched
        self.watching_tokens: set = set()
        
        # Stats
        self.total_trades = 0
        self.winning_trades = 0
        self.total_pnl_usd = 0.0
        
        # Control
        self.running = False
        self.start_time = None
    
    async def initialize(self):
        """Initialize system"""
        print("=" * 80)
        print(f"🚀 INITIALIZING BETA.4 SYSTEM ({self.mode.upper()} MODE)")
        print("=" * 80)
        print()
        
        # Initialize scanner
        try:
            await self.scanner.initialize()
            print("✅ Scanner initialized (BirdEye + DexScreener + Pump.fun)")
        except Exception as e:
            print(f"⚠️  Scanner initialization warning: {e}")
            print("   Will continue but may not find tokens")
        
        # Rest of your initialization code...
        
    # ... rest of your TradingSystem class stays the same ...
    
    async def _discovery_loop(self):
        """
        Discover new tokens using NEW unified scanner
        
        This now scans:
        - BirdEye (trending tokens)
        - DexScreener (trending pairs)
        - Pump.fun (new bonding curve tokens)
        """
        logger.info("🔍 Discovery loop started")
        
        while self.running:
            try:
                # Scan all sources at once!
                new_tokens = await self.scanner.scan()
                
                logger.info(f"📊 Scanner found {len(new_tokens)} tokens")
                
                # Add to watch list
                for token in new_tokens:
                    mint = token['mint']
                    if mint not in self.watching_tokens:
                        self.watching_tokens.add(mint)
                        # Store state for decision making
                        self.state_manager.update_state(mint, token)
                        symbol = token.get('symbol', 'UNKNOWN')
                        source = token.get('source', 'unknown')
                        logger.info(f"👀 Now watching: {symbol} ({source}) - {mint[:8]}...")
                
                # Wait 30 seconds between scans (don't spam APIs)
                await asyncio.sleep(30)
                
            except Exception as e:
                logger.error(f"Discovery error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                await asyncio.sleep(60)  # Wait longer on error


# ... rest of your runner.py stays the same ...
```

---

## 🎯 What You Get

After integration, your system will:

1. ✅ Scan **3 sources** instead of 1
2. ✅ Find **Pump.fun tokens** (early opportunities!)
3. ✅ Get **more token data** (trades, security, etc)
4. ✅ Use **standard format** for everything
5. ✅ Have **better error handling**
6. ✅ **No manual scoring** - ML learns from outcomes

---

## 🧪 Testing the Integration

### 1. Test scanner first (standalone)

```bash
python test_new_scanner.py
```

You should see tokens from all 3 sources.

### 2. Test runner with new scanner

```bash
python runner.py --mode simulate --hours 0.1 --bankroll 50
```

Watch the logs. You should see:
```
✅ Scanner initialized (BirdEye + DexScreener + Pump.fun)
🔍 Discovery loop started
📊 Scanner found 45 tokens
👀 Now watching: BONK (birdeye) - DezXAZ8...
👀 Now watching: PEPE (dexscreener) - 3dgxH7c...
👀 Now watching: TRUMP (pumpfun) - 7GCihgD...
```

### 3. Monitor for a few minutes

You should see:
- Tokens being discovered from multiple sources
- ML agent making decisions on those tokens
- Trades happening in simulation

---

## 🐛 Common Issues

### Import Error
```
ImportError: No module named 'data_sources'
```

**Fix:** Make sure you're running from the project root:
```bash
cd C:\Users\k\projects\meme-beta.4
python runner.py
```

### Scanner Not Finding Tokens
```
📊 Scanner found 0 tokens
```

**Fix:** 
1. Check your .env file has BIRDEYE_API_KEY
2. Wait 60 seconds (might be rate limited)
3. Run test_new_scanner.py to see detailed errors

### Missing Dependencies
```
ModuleNotFoundError: No module named 'aiohttp'
```

**Fix:**
```bash
pip install aiohttp python-dotenv
```

---

## 📊 Expected Behavior

### Normal Operation

Every 30 seconds you'll see:
```
🔍 Scanning BirdEye...
✅ BirdEye: 20 new tokens
🔍 Scanning DexScreener...
✅ DexScreener: 15 new tokens
🔍 Scanning Pump.fun...
✅ Pump.fun: 5 new tokens
💎 Enriching 40 tokens...
✅ SCAN COMPLETE: 40 total tokens
```

Then:
```
👀 Now watching: BONK (birdeye) - DezXAZ8...
👀 Now watching: PEPE (dexscreener) - 3dgxH7c...
👀 Now watching: MAGA (pumpfun) - 7GCihgD...
```

Then the ML agent will start analyzing and making decisions!

---

## 🎉 Benefits

**Before (Old Scanner):**
- Only BirdEye
- Manual filtering/scoring
- Missing Pump.fun opportunities
- Complex code

**After (New Scanner):**
- BirdEye + DexScreener + Pump.fun
- No manual filtering - ML learns
- Catches early Pump.fun tokens
- Clean, simple code

---

## 💡 Pro Tips

### 1. Adjust scan frequency

In `_discovery_loop`, change this line:
```python
await asyncio.sleep(30)  # REPLACE_ME: 30 seconds, 60 seconds, etc
```

### 2. Prioritize Pump.fun tokens

After getting tokens, you can prioritize:
```python
# Sort so Pump.fun tokens are checked first
new_tokens.sort(key=lambda t: t.get('is_pump_token', False), reverse=True)
```

### 3. Filter by source

If you only want certain sources:
```python
# Only Pump.fun tokens
pump_tokens = [t for t in new_tokens if t['source'] == 'pumpfun']

# Only tokens with good liquidity
liquid_tokens = [t for t in new_tokens if t.get('liquidity_usd', 0) > 10000]
```

But remember: **Let the ML learn what works!** Don't over-filter.

---

## ✅ Checklist

Before running your system:

- [ ] Test scanner: `python test_new_scanner.py`
- [ ] Scanner finds tokens from all 3 sources
- [ ] Update runner.py import
- [ ] Update scanner initialization
- [ ] Add BIRDEYE_API_KEY to .env (or use default)
- [ ] Add HELIUS_API_KEY to .env (optional)
- [ ] Test runner: `python runner.py --mode simulate --hours 0.1`
- [ ] Verify tokens are being discovered
- [ ] Verify ML agent is making decisions
- [ ] Let it run and learn!

---

## 🚀 Ready to Go!

Your new scanner system is:
- ✅ Clean
- ✅ Working
- ✅ ML-friendly
- ✅ Well-documented

**Just integrate and let the ML agent learn from real outcomes!**

No more manual scoring. No more guessing. The agent learns what works by actually trading.

Good luck! 🎯

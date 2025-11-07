# 📁 BETA.4 FILE GUIDE - What Each File Does

**Quick reference for navigating beta.4**

---

## 📚 Documentation Files (START HERE!)

| File | Purpose | Read When |
|------|---------|-----------|
| **FINAL_SUMMARY.md** | 🌟 Complete overview | Read FIRST |
| **PUMPFUN_UPGRADE.md** | What changed from beta.3.1 | Upgrading |
| **PUMPFUN_GUIDE.md** | Complete Pump.fun strategy | Learning to trade |
| **QUICK_START.md** | 10-minute setup | Getting started |
| **README.md** | System overview | Want details |
| **ARCHITECTURE.md** | How system works | Understanding design |
| **UPGRADE_GUIDE.md** | Migration from beta.3.1 | Detailed migration |

---

## ⚙️ Configuration Files

| File | Purpose | Edit When |
|------|---------|-----------|
| `.env.example` | Template for secrets | Never (copy to .env) |
| `.env` | Your secrets (API keys, passwords) | Setting up |
| `config.yaml` | Strategy settings | Tuning strategy |
| `requirements.txt` | Python dependencies | Installing |
| `cli.py` | Command-line interface | Running commands |

---

## 🎪 Pump.fun Integration (NEW!)

| File | Purpose | Use For |
|------|---------|---------|
| `pumpfun/client.py` | Pump.fun API client | Bonding curve data |
| `pumpfun/__init__.py` | Module exports | Importing |
| `scanner/pumpfun_scanner.py` | Bonding curve scanner | Finding tokens |

**Key Functions in pumpfun/client.py:**
```python
# Get new tokens
new_tokens = await client.get_new_tokens(limit=50)

# Analyze token
analysis = await client.analyze_token("TOKEN_MINT")

# Monitor continuously
await client.monitor_new_tokens(callback)
```

---

## 📊 Birdeye Integration

| File | Purpose | Use For |
|------|---------|---------|
| `birdeye/client.py` | Birdeye API (60+ endpoints) | Market data, security |
| `birdeye/__init__.py` | Module exports | Importing |

**Key Functions in birdeye/client.py:**
```python
# Price
price = await client.get_price("TOKEN")

# Security (honeypot detection!)
security = await client.get_token_security("TOKEN")

# Smart money
traders = await client.get_top_traders("TOKEN")

# Holders
holders = await client.get_token_holders("TOKEN")

# Overview (MOST USEFUL!)
overview = await client.get_token_overview("TOKEN")
```

---

## 🔍 Scanner Modules

| File | Purpose | Use For |
|------|---------|---------|
| `scanner/pumpfun_scanner.py` | **Pump.fun scanner** | Bonding curve tokens |
| `scanner/runner.py` | Raydium scanner (original) | Traditional pools |

**Which to use:**
- **Pump.fun** = Earlier entries (10-50× earlier!)
- **Raydium** = Traditional DEX pools

---

## 🛡️ Safety & Risk

| File | Purpose | Key Concepts |
|------|---------|--------------|
| `safety/risk_score.py` | Risk grading | LOW/MEDIUM/HIGH/CRITICAL |

**Key Functions:**
```python
from safety.risk_score import calculate_risk_score

risk_level, warnings, details = calculate_risk_score(features, safety)

# Risk levels:
# LOW: Full position ($20)
# MEDIUM: 40% position ($8)
# HIGH: 20% position ($4)
# CRITICAL: Skip
```

---

## 📈 Trading Policy

| File | Purpose | Key Concepts |
|------|---------|--------------|
| `policy/policy.py` | Trading decisions | Micro-entries, exits |

**Key Functions:**
```python
from policy.policy import create_policy

policy = create_policy(bankroll=50)

# Entry decision
action, details = policy.decide_entry(token, risk_level)

# Exit decision
action, details = policy.decide_exit(position, price, features, risk)
```

**Micro-Entry Strategy:**
- Entry 1: $12 (40%)
- Entry 2: $18 (30%) after 2 min
- Entry 3: $20 (30%) after 4 min

**Exit Ladder:**
- +45%: Sell 40%
- +100%: Sell 40%
- Trail 20%

---

## 🎮 Execution Simulator

| File | Purpose | Key Concepts |
|------|---------|--------------|
| `sim_exec/simulator.py` | Realistic fills | Latency, slippage, fees |

**Key Functions:**
```python
from sim_exec.simulator import create_simulator

simulator = create_simulator()

# Simulate buy
result = simulator.simulate_buy(
    amount_usd=50,
    current_price=0.001,
    liquidity_usd=10000,
    reserve_tokens=10000000
)

if result.success():
    print(f"Tokens: {result.tokens_received}")
    print(f"Slippage: {result.slippage_pct:.2f}%")
```

**What it simulates:**
- ✅ Latency (200-800ms)
- ✅ Bundle failures (5%)
- ✅ AMM impact
- ✅ Dynamic slippage (1-3%)
- ✅ Fees (Raydium + Jito)
- ✅ Failed exits

---

## 🧠 Feature Engineering

| File | Purpose | Use For |
|------|---------|---------|
| `feature_engineer/smart_wallet_graph.py` | Smart-money tracking | Following whales |

**Key Functions:**
```python
from feature_engineer.smart_wallet_graph import create_smart_wallet_graph

graph = create_smart_wallet_graph(30)  # 30 days

# Load history
graph.load_historical_data(trades)

# Extract features
features = graph.extract_features("TOKEN", created_time)

# Smart money score
if features['smart_money_score'] > 5.0:
    print("🚨 Profitable wallets are entering!")
```

---

## 🗂️ Directory Structure

```
meme-beta.4/
│
├── 📚 Documentation/
│   ├── FINAL_SUMMARY.md       ← Read FIRST
│   ├── PUMPFUN_UPGRADE.md     ← What changed
│   ├── PUMPFUN_GUIDE.md       ← Trading strategy
│   ├── QUICK_START.md         ← Fast setup
│   ├── README.md              ← System overview
│   ├── ARCHITECTURE.md        ← System design
│   └── UPGRADE_GUIDE.md       ← Migration guide
│
├── ⚙️ Configuration/
│   ├── .env.example           ← Template (copy to .env)
│   ├── config.yaml            ← Strategy settings
│   ├── requirements.txt       ← Dependencies
│   └── cli.py                 ← Command interface
│
├── 🎪 Pump.fun/ (NEW!)
│   ├── pumpfun/
│   │   ├── client.py          ← Bonding curve API
│   │   └── __init__.py
│   └── scanner/
│       └── pumpfun_scanner.py ← Bonding curve scanner
│
├── 📊 Birdeye/
│   ├── birdeye/
│   │   ├── client.py          ← 60+ API endpoints
│   │   └── __init__.py
│   └── scanner/
│       └── runner.py          ← Original scanner
│
├── 🛡️ Safety/
│   └── safety/
│       └── risk_score.py      ← Risk grading
│
├── 📈 Trading/
│   ├── policy/
│   │   └── policy.py          ← Trading decisions
│   └── sim_exec/
│       └── simulator.py       ← Execution simulator
│
└── 🧠 Features/
    └── feature_engineer/
        └── smart_wallet_graph.py  ← Smart-money tracking
```

---

## 🚀 Common Tasks

### 1. Run Pump.fun Scanner
```bash
python scanner/pumpfun_scanner.py
```
**What it does:** Finds bonding curve tokens at 10-70% progress

### 2. Test Birdeye Integration
```python
# test_birdeye.py
import asyncio
from birdeye import create_birdeye_client

async def test():
    client = create_birdeye_client()
    
    # USDC (should always work)
    usdc = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    price = await client.get_price(usdc)
    print(f"USDC: ${price['value']}")
    
    await client.close()

asyncio.run(test())
```

### 3. Test Pump.fun Client
```python
# test_pumpfun.py
import asyncio
import os
from dotenv import load_dotenv
from pumpfun import create_pumpfun_client

async def test():
    load_dotenv()
    client = create_pumpfun_client(os.getenv('HELIUS_API_KEY'))
    
    tokens = await client.get_new_tokens(10)
    print(f"Found {len(tokens)} recent Pump.fun tokens")
    
    await client.close()

asyncio.run(test())
```

### 4. Test Risk Scoring
```python
# test_risk.py
from safety.risk_score import calculate_risk_score

features = {
    'liq_usd': 8000,
    'fdv_to_liq': 15,
    'top5_pct': 45
}

safety_results = {
    'authorities': {'mint_revoked': False, 'freeze_revoked': True},
    'honeypot_tax': 0.08
}

risk_level, warnings, details = calculate_risk_score(features, safety_results)

print(f"Risk: {risk_level}")
print(f"Warnings: {len(warnings)}")
for w in warnings:
    print(f"  - {w['message']}")
```

---

## 🎯 Learning Path

### Day 1: Understand the System
```
Read in order:
1. FINAL_SUMMARY.md
2. PUMPFUN_UPGRADE.md
3. PUMPFUN_GUIDE.md
```

### Day 2: Set Up
```
1. Install: pip install -r requirements.txt
2. Configure: Edit .env (add HELIUS_API_KEY)
3. Test: python scanner/pumpfun_scanner.py
```

### Day 3: Learn Code
```
Read (all heavily commented):
1. pumpfun/client.py
2. scanner/pumpfun_scanner.py
3. safety/risk_score.py
```

### Day 4: Understand Strategy
```
1. Read policy/policy.py (micro-entries)
2. Read sim_exec/simulator.py (execution)
3. Configure config.yaml (your style)
```

### Day 5: Start Trading
```
1. Paper trade (track scanner finds)
2. Calculate hypothetical profits
3. Start with small real positions
```

---

## 🔍 Finding Specific Information

### "How do I enter a trade?"
→ Read `policy/policy.py` (see `decide_entry` function)

### "What are bonding curves?"
→ Read `PUMPFUN_GUIDE.md` (section: Bonding Curve Explained)

### "How do I check for honeypots?"
→ Read `birdeye/client.py` (see `get_token_security` function)

### "How does risk scoring work?"
→ Read `safety/risk_score.py` (see `calculate_risk` function)

### "What's the exit strategy?"
→ Read `policy/policy.py` (see `decide_exit` function)

### "How do I track smart wallets?"
→ Read `feature_engineer/smart_wallet_graph.py`

### "How does execution work?"
→ Read `sim_exec/simulator.py` (see `simulate_buy` function)

### "How do I configure thresholds?"
→ Edit `config.yaml` (all settings explained)

---

## ⚡ Quick Commands Reference

```bash
# Activate environment
.venv\Scripts\activate

# Run Pump.fun scanner
python scanner/pumpfun_scanner.py

# Run Raydium scanner (original)
python scanner/runner.py

# Test Birdeye
python test_birdeye.py

# Test Pump.fun
python test_pumpfun.py

# Initialize database (when ready)
python cli.py init_db

# Run complete system (when ready)
python cli.py run
```

---

## 🎓 Code Comment Quality

**All files have extensive comments like this:**

```python
def calculate_risk_score(features: Dict, safety: Dict) -> Tuple[str, List, Dict]:
    """
    Calculate risk level for a token
    
    Args:
        features: Token features (liq_usd, fdv_to_liq, etc.)
        safety: Safety check results
    
    Returns:
        (risk_level, warnings, details) tuple
        
    What it does:
        1. Checks liquidity (LOW/MED/HIGH threshold)
        2. Checks LP/MC ratio (bubble detection)
        3. Checks authorities (mint/freeze)
        4. Counts warnings
        5. Assigns risk level:
           - 0-1 warnings = LOW
           - 2-3 warnings = MEDIUM
           - 4-5 warnings = HIGH
           - 6+ warnings = CRITICAL
    
    Example:
        risk, warnings, details = calculate_risk_score(token, safety)
        
        if risk == "LOW":
            enter_with_full_position()
        elif risk == "MEDIUM":
            enter_with_half_position()
    """
    # Function code here...
```

**Perfect for Python beginners!**

---

## ✅ File Checklist

Created files:
- [x] FINAL_SUMMARY.md (complete overview)
- [x] PUMPFUN_UPGRADE.md (what changed)
- [x] PUMPFUN_GUIDE.md (trading strategy)
- [x] pumpfun/client.py (Pump.fun API)
- [x] scanner/pumpfun_scanner.py (bonding curve scanner)
- [x] birdeye/client.py (60+ endpoints)
- [x] safety/risk_score.py (risk grading)
- [x] policy/policy.py (micro-entries + exits)
- [x] sim_exec/simulator.py (realistic execution)
- [x] feature_engineer/smart_wallet_graph.py (smart-money)
- [x] config.yaml (all settings)
- [x] requirements.txt (dependencies)
- [x] .env.example (template)

---

**You now have COMPLETE documentation and code for Pump.fun trading!**

**Navigate using this guide to find exactly what you need!**

**Happy trading! 🎪💰📈**

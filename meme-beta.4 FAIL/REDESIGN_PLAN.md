# DATA SCRAPING SYSTEM REDESIGN - BETA.4

## What We're Changing

### OLD SYSTEM (Beta.4 Current)
- Scanner polls Birdeye/Dexscreener trending lists
- Only finds tokens that are ALREADY trending (late to the party!)
- Missed the fresh mints with real potential
- No real-time detection

### NEW SYSTEM (Following Instructions)
- **Helius Webhooks** catch tokens at MINT time (seconds after creation!)
- **Dexscreener** tracks first liquidity pool (Raydium/Orca)
- **Birdeye** provides price/volume enrichment
- ML model is the ONLY decision maker
- System feeds fresh signals → ML decides → Simulate trade → Learn from outcome

---

## Architecture

```
BLOCKCHAIN EVENT
    ↓
HELIUS WEBHOOK (Real-time mint detection)
    ↓
MINT DETECTED → Fetch token metadata
    ↓
DEXSCREENER (Watch for first liquidity pool)
    ↓
FIRST POOL DETECTED → Extract pair data
    ↓
MINIMAL SAFETY PRE-GATE (cheap checks to filter obvious rugs)
    ├─ mint_authority_revoked? ✓/✗
    ├─ freeze_authority_disabled? ✓/✗
    ├─ usd_liquidity >= $3k? ✓/✗
    ├─ top_holder_pct <= 60%? ✓/✗
    └─ If FAIL → Reject & log reason
    ↓
FEATURE EXTRACTION (30+ features)
    ├─ Static/token features (from Helius/RPC)
    ├─ Pool/liquidity features (Dexscreener + Birdeye)
    ├─ Early trade/momentum features
    └─ Risk heuristics
    ↓
ML MODEL INFERENCE (your existing ML model)
    ├─ Input: feature vector
    ├─ Output: score (0-1), class, rationale
    └─ Decision: Alert if score ≥ 0.7
    ↓
ALERT PAYLOAD (Discord + DB)
    ├─ Core metrics
    ├─ Risk chips
    ├─ Links to Dexscreener/Birdeye
    └─ Store for backtesting
    ↓
SIMULATION EXECUTION (your sim_exec system)
    ├─ Simulate entry with live data
    ├─ Track position
    └─ Record outcome
    ↓
FEEDBACK LOOP (for training)
    ├─ Label outcomes (max return, drawdown, etc.)
    └─ Append to dataset for retraining
```

---

## Files to DELETE

These old scanner files are no longer needed:

```
scanner/
├─ active_scanner.py          ❌ DELETE (polls trending - too slow)
├─ birdeye_scanner.py         ❌ DELETE (polls trending - too slow)
├─ integrated_scanner.py      ❌ DELETE (old approach)
├─ pumpfun_scanner.py         ❌ DELETE (not following new architecture)
└─ unified_scanner.py         ❌ DELETE (not following new architecture)
```

---

## New Files to CREATE

```
data_pipeline/
├─ __init__.py
├─ helius_webhook_listener.py    # NEW - Listen for mint events
├─ token_monitor.py               # NEW - Monitor tokens from mint → first trade
├─ safety_pregate.py              # NEW - Fast cheap safety checks
├─ feature_extractor.py           # NEW - Extract 30+ features
├─ ml_interface.py                # NEW - Interface to your ML model
├─ alert_publisher.py             # NEW - Publish alerts (Discord + DB)
└─ feedback_collector.py          # NEW - Collect outcomes for training
```

Keep existing:
```
data_sources/
├─ dexscreener_client.py          ✅ KEEP (update for new pair endpoint)
├─ birdeye_client.py              ✅ KEEP (update for OHLCV endpoint)
└─ base_client.py                 ✅ KEEP (no changes)
```

---

## Implementation Steps

### Step 1: Helius Webhook Listener
- Subscribe to TOKEN_MINT events
- Extract mint address, metadata
- Pass to Token Monitor

### Step 2: Token Monitor
- Track each mint from creation → first liquidity
- Poll Dexscreener for new pairs (pair appears within seconds-minutes)
- When pool found → trigger Feature Extractor

### Step 3: Safety Pre-Gate
- Run cheap checks BEFORE ML:
  - mint_authority_revoked
  - freeze_authority_disabled
  - usd_liquidity >= MIN_LIQ ($3k-$5k configurable)
  - top_holder_pct <= MAX_TOP_HOLDER (60% configurable)
  - decimals sensible (6-9)
  - transfer feasibility test (simulate tiny buy/sell)
- If ANY fail → reject & log reason
- If ALL pass → forward to ML

### Step 4: Feature Extraction
Extract these features at T0 (pool init) and rolling every N seconds:

**Static/Token Features:**
- decimals, total_supply, symbol/name length entropy
- mint_authority_revoked, freeze_authority_disabled
- top_k_holder_percents (top1/top3/top10)
- holder_count_estimate
- deployer_wallet flags

**Pool/Liquidity Features:**
- usd_liquidity (base/quote & total)
- LP recipient type (locker/timelock/deployer)
- LP burn/lock signal
- initial_price, price_stability in first N trades

**Early Trade/Momentum Features:**
- buy_count, sell_count, buy_sell_ratio
- unique_buyer_count, unique_seller_count
- volume_base, volume_usd (1m/3m windows)
- vwaps, micro-trend slopes (dP/dt over 15/30/60s)
- slippage_estimate for target trade size
- spread proxy
- time-since-pool-init (pair_age_seconds)

**Risk Heuristics:**
- suspicious_tax/blacklist indicators
- router non-standardness flag
- deployer activity around pool init

### Step 5: ML Interface
- Load your trained ML model
- Pass feature vector
- Get score, probabilities, rationale
- Decision: alert if score ≥ THRESHOLD (0.7 configurable)
- Allow re-alerts if score crosses threshold

### Step 6: Alert Publisher
Create alert payload:
```json
{
  "title": "SYMBOL - Fresh Pair Detected",
  "core": {
    "mc_fdv": "$X / $Y",
    "usd_liquidity": "$Z",
    "pair_age_seconds": N,
    "buy_sell_ratio_60s": X.X,
    "volume_1m": "$X",
    "volume_3m": "$Y",
    "slippage_test_result": "0.5%",
    "model_score": 0.85
  },
  "links": {
    "dexscreener_pair": "https://...",
    "first_liq_tx": "https://...",
    "birdeye_price": "https://..."
  },
  "risk_chips": {
    "mint_revoked": "✅",
    "freeze_disabled": "✅",
    "lp_lock_burn": "✅",
    "top1_pct": "5%"
  }
}
```

### Step 7: Feedback Loop
- Continuously sample outcomes per alerted token
- Track max return in 10/30/60 min
- Track drawdown, exit feasibility
- Label outcomes and append to dataset
- Track "missed winners" (high performers that didn't cross threshold)

---

## Configuration Changes Needed

Add to `config.yaml`:

```yaml
# DATA PIPELINE (NEW)
data_pipeline:
  # Helius webhook
  helius_webhook_port: 8080
  helius_webhook_path: "/webhook/mint"
  
  # Token monitoring
  max_concurrent_tokens: 100  # Monitor up to 100 tokens at once
  token_timeout_minutes: 30   # Stop monitoring after 30 min
  
  # Safety pre-gate
  min_liq_usd: 3000           # $3k minimum
  max_top_holder_pct: 0.60    # 60% max top holder
  transfer_test_enabled: true
  
  # Feature extraction
  feature_windows: [15, 30, 60]  # Extract features at 15s, 30s, 60s intervals
  
  # ML model
  model_path: "models/memecoin_ranker_v1.pkl"
  model_threshold: 0.7        # Alert if score ≥ 0.7
  allow_realerts: true
  realer_debounce_sec: 90
  
  # Alert publishing
  discord_enabled: true
  discord_webhook_url: "REPLACE_ME"
  db_enabled: true
  
  # Feedback loop
  outcome_sample_intervals: [10, 30, 60]  # Sample at 10min, 30min, 60min
  track_missed_winners: true
  missed_winner_threshold: 5.0  # 5× return = "missed winner"
```

---

## Expected Behavior

1. **Latency**: Mint → first alert within 5-30 seconds
2. **Precision**: Only alert on ML-approved tokens (high score)
3. **Learning**: Every alert → simulation → outcome → training data
4. **Scalability**: Handle 50-100 new mints per hour

---

## Next Steps

1. I'll create all new files with FULL DROP-IN CODE
2. Add comments explaining every section
3. Mark any values you need to replace with "REPLACE_ME"
4. Update existing clients for new endpoints
5. Create a runner script to start the whole system

Ready to proceed?

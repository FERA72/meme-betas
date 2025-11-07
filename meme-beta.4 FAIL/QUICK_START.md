# 🎯 QUICK START GUIDE - Real-Time Pipeline

## What You Have Now

A **COMPLETE WORKING SYSTEM** that:
1. ✅ Detects new token mints in real-time (via Helius webhooks)
2. ✅ Monitors for liquidity pools (via Dexscreener)
3. ✅ Runs safety checks (filters obvious rugs)
4. ✅ Extracts 30+ features (for ML model)
5. ✅ Gets ML decision (using your existing ml_agent)
6. ✅ Simulates trades with live data
7. ✅ Learns from outcomes (improves over time)

## 🚀 Quick Start (3 Steps)

### Step 1: Configure Helius Webhooks (5 minutes)

1. Go to: https://dashboard.helius.dev
2. Sign up / Log in (free tier available)
3. Create a new webhook:
   - **Events**: Subscribe to `TOKEN_MINT`
   - **Webhook URL**: `http://YOUR_PUBLIC_IP:8080/webhook/mint`
   - **Chain**: Solana
4. Save webhook

**Note**: If testing locally, you can use ngrok:
```bash
ngrok http 8080
# Use the ngrok URL in Helius dashboard
```

### Step 2: Configure Environment (2 minutes)

Edit `.env` file (or create if missing):
```env
# API Keys
BIRDEYE_API_KEY=ee063c7ec72c40e6bd99caa112da802a

# Webhook Settings
WEBHOOK_PORT=8080

# Safety Thresholds
MIN_LIQ_USD=3000
MAX_TOP_HOLDER_PCT=0.60

# ML Model (optional - leave empty to start fresh)
ML_MODEL_PATH=
```

### Step 3: Run The System (1 command)

```bash
python run_realtime_pipeline.py
```

That's it! 🎉

## What You'll See

```
🚀 REAL-TIME MEMECOIN TRADING PIPELINE
========================================

This system will:
  1. Detect new token mints via Helius webhooks
  2. Monitor for liquidity pools
  3. Run safety pre-gate checks
  4. Extract 30+ features
  5. Get ML agent decision
  6. Simulate trades with live data
  7. Learn from outcomes

📋 Configuration:
   BirdEye API Key: ee063c7ec72c40e6...
   Webhook Port: 8080
   Min Liquidity: $3,000
   Max Top Holder: 60%
   ML Model: None (starting fresh)

========================================

✅ Real-time Pipeline initialized!
🚀 STARTING REAL-TIME PIPELINE
========================================
✅ All components started
📡 Waiting for Helius webhooks...
💡 Configure webhooks in Helius dashboard to point here
```

Then when a mint is detected:

```
========================================
🪙 NEW MINT DETECTED: 7vfCXTU...
   Symbol: PEPE
   Deployer: 9wFFyRf...
========================================
👀 Now monitoring: 7vfCXTU... (PEPE)

[10 seconds later...]

💧 POOL DETECTED: PEPE
   Liquidity: $5,234
   Time to pool: 8s
========================================
🚦 Running safety pre-gate...
✅ Safety PASSED

🔧 Extracting features...
✅ Extracted 45 features

🤖 Getting ML decision...
✅ ML APPROVED - Starting simulation

📊 STARTING SIMULATION #1
   Token: PEPE
   Entry price: $0.00001234
   Liquidity: $5,234

👀 Monitoring simulation...
📈 PEPE: PnL +42.8% | 2m
🚪 Exit signal: take_profit

🏁 SIMULATION COMPLETE: PEPE
   Exit reason: take_profit
   PnL: +42.80%
   Multiplier: 1.43×
   Duration: 2.5 minutes
========================================
```

## 📊 Check System Status

The system logs stats periodically. You'll see:

```
========================================
📊 PIPELINE STATISTICS
   Mints detected: 247
   Pools found: 189
   Passed safety: 67
   ML approved: 23
   Simulations: 23
   Active sims: 3
   ML trades learned: 20
   ML mode: BOOTSTRAP
========================================
```

## 🎓 ML Learning Progress

The system starts in **BOOTSTRAP MODE**:
- Uses rule-based logic for first 100 trades
- Collects training data
- After 100 trades → switches to **AI MODE**
- AI then makes all decisions

You'll see:
```
📚 Training progress: 50 trades | Avg loss: 0.1234

[After 100 trades...]

🎓 BOOTSTRAP COMPLETE! Learned from 100 trades.
📊 Also tracked 234 rejections.
🤖 AI NOW IN CONTROL - Making all decisions!
```

## 🔧 Customization

### Adjust Safety Thresholds

In `.env`:
```env
MIN_LIQ_USD=5000          # Increase for safer tokens
MAX_TOP_HOLDER_PCT=0.50   # Decrease for less concentration risk
```

### Adjust Monitoring

In `realtime_pipeline.py`:
```python
self.token_monitor = TokenMonitor(
    max_concurrent_tokens=50,        # Monitor fewer tokens at once
    pool_check_interval_seconds=5,   # Check more frequently
    timeout_minutes=20               # Stop monitoring sooner
)
```

### Adjust Simulation Parameters

The system uses your existing ML agent settings for:
- Position sizing
- Entry logic
- Exit logic
- Stop losses
- Take profits

These are in `ml_agent/agent.py` (no changes needed!)

## 🐛 Troubleshooting

### No webhooks received?
- ✅ Check Helius dashboard - webhook configured?
- ✅ Check URL is correct
- ✅ Check port 8080 is open
- ✅ Test locally: `curl http://localhost:8080/webhook/mint`

### No pools detected?
- ✅ Normal! Not all mints get pools
- ✅ System will timeout and move on
- ✅ Check Dexscreener API isn't rate limiting

### ML not learning?
- ✅ Needs 100 trades minimum
- ✅ Check `ml_agent.trades_learned` count
- ✅ Model auto-saves every 10 trades

### Too many mints?
- ✅ Increase `MIN_LIQ_USD` to filter more
- ✅ Decrease `max_concurrent_tokens`
- ✅ System auto-removes timeouts

## 📁 Important Files

```
meme-beta.4/
├── run_realtime_pipeline.py         # ⭐ RUN THIS
├── NEW_PIPELINE_README.md           # Full documentation
├── QUICK_START.md                   # This file
│
├── data_pipeline/                   # New real-time system
│   ├── helius_webhook_listener.py
│   ├── token_monitor.py
│   ├── safety_pregate.py
│   ├── feature_extractor.py
│   └── realtime_pipeline.py
│
├── ml_agent/                        # Existing (no changes)
│   └── agent.py
│
└── data_sources/                    # Existing (no changes)
    ├── dexscreener_client.py
    └── birdeye_client.py
```

## ⚠️ Important Notes

**This is SIMULATION mode:**
- No real trades executed
- System simulates with live data
- ML learns from simulated outcomes
- Perfect for testing!

**When ready for real trading:**
1. Verify ML is trained (100+ trades)
2. Check simulation accuracy
3. Start with tiny positions
4. Monitor closely

## 🎯 Expected Behavior

**First Hour:**
- May detect 10-50 mints
- Most won't get pools (normal!)
- 2-5 might pass safety
- 1-2 might get ML approved

**First Day:**
- 100-500 mints detected
- 20-50 pools found
- 5-15 pass safety
- 2-10 simulations
- ML learning progress: 10-30%

**First Week:**
- 1000+ mints detected
- 200+ pools found
- 50+ simulations
- ML ready for AI mode!

## 🚀 You're Ready!

Just run:
```bash
python run_realtime_pipeline.py
```

The system will:
1. ✅ Start listening for webhooks
2. ✅ Monitor new mints
3. ✅ Run safety checks
4. ✅ Extract features
5. ✅ Get ML decisions
6. ✅ Simulate trades
7. ✅ Learn and improve

**Watch the console** - everything is logged with clear emojis and messages!

Good luck! 🎰💰

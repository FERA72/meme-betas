# ✅ SYSTEM VERIFICATION CHECKLIST

Use this checklist to verify the system is working correctly.

## 📋 Pre-Flight Checks

### 1. Environment Setup
- [ ] `.env` file exists and has correct values
- [ ] `BIRDEYE_API_KEY` is set
- [ ] `WEBHOOK_PORT` is set (default 8080)
- [ ] Python virtual environment is activated
- [ ] All dependencies installed: `pip install -r requirements.txt`

### 2. Helius Webhooks
- [ ] Helius account created (dashboard.helius.dev)
- [ ] Webhook created for TOKEN_MINT events
- [ ] Webhook URL points to: `http://YOUR_IP:8080/webhook/mint`
- [ ] Webhook is enabled/active
- [ ] (Optional) ngrok running if testing locally

### 3. API Access
- [ ] BirdEye API responding (test with any existing script)
- [ ] Dexscreener API accessible (no rate limits)
- [ ] Port 8080 is open and not blocked by firewall

## 🚀 System Start Checks

### 4. Start the System
```bash
python run_realtime_pipeline.py
```

Expected output:
- [ ] "🚀 REAL-TIME MEMECOIN TRADING PIPELINE" header appears
- [ ] Configuration displays correctly
- [ ] "✅ Real-time Pipeline initialized!" message
- [ ] "🚀 STARTING REAL-TIME PIPELINE" message
- [ ] "✅ All components started" message
- [ ] "📡 Waiting for Helius webhooks..." message
- [ ] No error messages or tracebacks

## 🧪 Component Tests

### 5. Webhook Listener Test
Test webhook endpoint is working:
```bash
curl -X POST http://localhost:8080/webhook/mint \
  -H "Content-Type: application/json" \
  -d '{"events":[{"type":"TOKEN_MINT","mint":"test123"}]}'
```

Expected:
- [ ] Returns: `OK`
- [ ] Console shows: "📥 Webhook received"
- [ ] Console shows: "🪙 New mint detected: test123"

### 6. Wait for Real Webhook
Wait 5-10 minutes for a real mint to be detected.

Expected when mint detected:
- [ ] "🪙 NEW MINT DETECTED: [address]" appears
- [ ] Shows symbol, deployer info
- [ ] "👀 Now monitoring: [address]" appears
- [ ] "Active tokens: 1" (or higher)

### 7. Pool Detection Test
When pool is detected (may take 10-60 seconds):

Expected:
- [ ] "💧 POOL DETECTED: [symbol]" appears
- [ ] Shows liquidity amount
- [ ] Shows "Time to pool: Xs"
- [ ] No errors fetching pool data

### 8. Safety Pre-Gate Test
After pool detection:

Expected:
- [ ] "🚦 Running safety pre-gate..." appears
- [ ] Shows individual check results (✅ or ❌)
- [ ] Either "✅ Safety PASSED" or "❌ Safety REJECTED: [reason]"

### 9. Feature Extraction Test
If safety passed:

Expected:
- [ ] "🔧 Extracting features..." appears
- [ ] "✅ Extracted N features" (N should be 40-50)
- [ ] No errors during extraction

### 10. ML Decision Test
After feature extraction:

Expected:
- [ ] "🤖 Getting ML decision..." appears
- [ ] Shows "Should enter: True/False"
- [ ] Shows "Confidence: 0.XX"
- [ ] Either "✅ ML APPROVED" or "❌ ML REJECTED"

### 11. Simulation Test
If ML approved:

Expected:
- [ ] "📊 STARTING SIMULATION #N" appears
- [ ] Shows token, entry price, liquidity, confidence
- [ ] "👀 Monitoring simulation: [address]" appears
- [ ] Periodic updates: "📈 [address]: PnL +X.X% | Nm"

### 12. Exit Test
When simulation exits:

Expected:
- [ ] "🚪 Exit signal: [address] - [reason]" appears
- [ ] "🏁 SIMULATION COMPLETE: [symbol]" appears
- [ ] Shows exit reason, PnL, multiplier, duration
- [ ] "📚 Training progress: N trades" appears
- [ ] Model saves every 10 trades: "💾 Model saved: models/..."

## 📊 Statistics Checks

### 13. Pipeline Stats
After 30 minutes of running:

Expected minimum:
- [ ] Mints detected: ≥ 5
- [ ] Some pools found (not all mints get pools - normal!)
- [ ] At least 1 passed safety OR clear rejection reasons logged
- [ ] System is stable (no crashes or errors)

### 14. ML Learning Progress
After 1-2 hours:

Expected:
- [ ] At least 1 simulation completed
- [ ] ML trades learned: ≥ 1
- [ ] Training loss logged
- [ ] Model saved to models/ folder
- [ ] No errors in learning process

## 🐛 Common Issues & Fixes

### Issue: No webhooks received
**Symptoms:**
- System starts but no mints detected
- "Waiting for Helius webhooks..." message stays forever

**Check:**
- [ ] Helius webhook is enabled in dashboard
- [ ] Webhook URL is correct: `http://YOUR_IP:8080/webhook/mint`
- [ ] Port 8080 is open: `netstat -an | grep 8080`
- [ ] Test locally: `curl http://localhost:8080/webhook/mint`

**Fix:**
- Update webhook URL in Helius dashboard
- Open port 8080 in firewall
- Use ngrok for local testing

### Issue: Pools not detected
**Symptoms:**
- Mints detected but no pools found
- "⏳ No pools yet..." message repeats

**Check:**
- [ ] This is NORMAL! Many mints never get liquidity pools
- [ ] System will timeout after 30 min and move on
- [ ] Check if Dexscreener API is working: Visit dexscreener.com

**Fix:**
- Wait longer (pools can take 1-5 minutes)
- If ALL mints timeout, check Dexscreener API
- Verify internet connection

### Issue: All tokens rejected by safety
**Symptoms:**
- Pools detected but all rejected
- "❌ Safety REJECTED: [reason]" for every token

**Check:**
- [ ] Rejection reasons in logs
- [ ] Thresholds too strict?

**Fix:**
```env
# In .env, try more lenient thresholds:
MIN_LIQ_USD=1000        # Lower from 3000
MAX_TOP_HOLDER_PCT=0.80 # Higher from 0.60
```

### Issue: ML never approves
**Symptoms:**
- Safety passes but ML always rejects
- "❌ ML REJECTED - Skipping" for every token

**Check:**
- [ ] ML is in bootstrap mode (first 100 trades)
- [ ] Bootstrap rules may be strict
- [ ] Check ml_agent/agent.py bootstrap logic

**Fix:**
- Wait for more tokens (bootstrap logic is conservative)
- Adjust bootstrap rules in `ml_agent/agent.py`
- Or load a pre-trained model

### Issue: Simulations not completing
**Symptoms:**
- Simulations start but never exit
- No "🏁 SIMULATION COMPLETE" messages

**Check:**
- [ ] Price data is updating (check logs)
- [ ] Exit conditions are being checked
- [ ] Timeout is set (default 60 minutes)

**Fix:**
- Check if Dexscreener API is providing prices
- Simulations should timeout after 60 min automatically
- Check console for errors in monitoring loop

## ✅ Success Criteria

Your system is working correctly if:

### Minimum (After 1 hour)
- [x] System starts without errors
- [x] At least 1 webhook received
- [x] At least 1 mint monitored
- [x] No crashes or exceptions
- [x] Logs are clear and informative

### Good (After 24 hours)
- [x] 50+ mints detected
- [x] 10+ pools found
- [x] 2+ tokens passed safety
- [x] 1+ simulation completed
- [x] ML learning progress visible
- [x] System is stable

### Excellent (After 1 week)
- [x] 500+ mints detected
- [x] 100+ pools found
- [x] 20+ simulations completed
- [x] ML exited bootstrap mode (100 trades)
- [x] Model saved and improving
- [x] Zero downtime

## 📝 Final Verification

- [ ] Read QUICK_START.md
- [ ] Read NEW_PIPELINE_README.md
- [ ] Understand COMPLETION_SUMMARY.md
- [ ] Completed all checklist items above
- [ ] System running stable for 24+ hours
- [ ] Ready to monitor and optimize!

## 🎉 You're Done!

If all checks pass, your system is **fully operational**!

Monitor logs and let ML learn. After 100 trades, it will switch to AI mode and start making smarter decisions.

For issues, check:
1. Console logs (very detailed)
2. Error messages (explain what's wrong)
3. Documentation files
4. Code comments (every file explained)

Good luck! 🚀

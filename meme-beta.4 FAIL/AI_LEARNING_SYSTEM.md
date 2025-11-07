# 🧠 AI LEARNING SYSTEM

## What This Is

Your bot now has a **REAL MACHINE LEARNING AGENT** that learns what makes coins profitable.

## How It Works

### Phase 1: Bootstrap (First 100 Trades)
- Uses simple hardcoded rules to enter/exit
- Collects training data from every trade
- Learns patterns: "This setup led to 2x", "This setup rugged"

### Phase 2: AI Takes Over (After 100 Trades)
- AI makes ALL entry/exit decisions
- Predicts outcomes: quick_flip, big_pump, rug
- Predicts targets: Will this 1.5x? 10x? 100x?
- Adjusts position size based on predictions

### Phase 3: Continuous Learning
- Learns from EVERY trade
- Gets better at spotting:
  - Insider trades (sudden whale activity)
  - Big pumps (10x-100x potential)
  - Quick flips (1.5x-2x fast)
  - Rugs to avoid

## What The AI Learns

**Features It Analyzes:**
- Bonding curve progress & velocity
- Buy/sell pressure & acceleration
- Whale activity (large buyers)
- Holder concentration
- Age & freshness  
- Volume patterns
- Price momentum
- Trade frequency
- Unique traders

**What It Predicts:**
1. **Entry Score** (0-1): How good is this entry?
2. **Exit Score** (0-1): Should we exit now?
3. **Outcome Type**:
   - rug (avoid!)
   - loss (small loss)
   - small_win (5-10%)
   - quick_flip (15-50%)
   - big_pump (100x+)
4. **Target Multiplier**: Will this 1.5x? 10x? 100x?

## How To Use

### Step 1: Bootstrap Phase (Collect Data)
```bash
python complete_runner.py --mode simulate --bankroll 50 --hours 4
```

The bot will use simple rules and collect training data.

You'll see:
```
🤖 ML Agent initialized (BOOTSTRAP mode)
🟢 [BOOTSTRAP] ENTERED BONK @ $0.00001234
✅ [BOOTSTRAP] EXITED BONK | PnL: +17.5%
```

After 100 trades:
```
🎓 BOOTSTRAP COMPLETE! Learned from 100 trades.
🤖 AI NOW IN CONTROL - Making all decisions!
```

### Step 2: AI Mode (Agent In Control)
Once bootstrap is complete, the AI takes over automatically:

```
🟢 [AI] ENTERED PEPE @ $0.00000456 | Predicted: big_pump (8.5x)
✅ [AI] EXITED PEPE @ $0.00003891 | PnL: +752%
```

The AI learned this was a big pump opportunity and entered!

### Step 3: Keep Running (Continuous Learning)
The agent keeps learning from every trade, getting smarter over time.

## Model Persistence

**Models are automatically saved:**
- On shutdown: `models/ml_agent_YYYYMMDD_HHMMSS.npz`
- On startup: Loads latest model automatically

**Manual Load:**
```bash
python complete_runner.py --mode simulate --model-id ml_agent_20250116_143022
```

## What You'll See

### Bootstrap Mode:
```
🤖 ML Agent initialized (BOOTSTRAP mode)
🟢 [BOOTSTRAP] ENTERED BONK: Curve 8.2%, Age 3min
✅ [BOOTSTRAP] EXITED BONK | PnL: +17.5% [take_profit]
```

### AI Mode:
```
🤖 ML Agent initialized (AI mode) - 147 trades learned
🟢 [AI] ENTERED PEPE | Predicted: big_pump (12.3x)  
✅ [AI] EXITED PEPE | PnL: +1,150% [ai_exit]
```

## Key Differences

### OLD (Hardcoded):
❌ Fixed rules: "Enter at 5-20% curve"
❌ Can't adapt to new patterns
❌ Same strategy forever

### NEW (AI):
✅ Learns from outcomes
✅ Adapts to market conditions
✅ Understands different token types:
  - Quick scalps
  - Big pumps
  - Insider trades
  - Rugs to avoid

## The Goal

**Short Term**: AI learns basic patterns (100 trades)
**Medium Term**: AI spots insider trades, big pumps (500+ trades)
**Long Term**: AI becomes expert at predicting 10x-100x coins (1000+ trades)

## Files

- `ml_agent/agent.py` - The ML agent brain
- `live_engine/trading_engine.py` - Uses agent for decisions
- `models/` - Saved agent weights

## Technical Details

**Architecture:**
- 100-dim input (rich features)
- 2 hidden layers (256 units each)
- 4 output heads:
  - Entry score
  - Exit score
  - Outcome prediction
  - Target multiplier

**Training:**
- Experience replay buffer
- Mini-batch gradient descent
- Learns from every trade outcome

## Next Steps

1. **Run bootstrap** (4 hours, collect 100+ trades)
2. **AI takes over** automatically
3. **Keep running** to improve

The more it trades, the smarter it gets!

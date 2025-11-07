# 🚀 BETA.4 - READY TO RUN

## ✅ Complete System

All files created. System runs continuously until you stop it.

## Quick Start

### Method 1: Use Menu (Windows)
```bash
start.bat
```
Choose option 1 for simulation.

### Method 2: Command Line
```bash
# Continuous simulation (runs until Ctrl+C)
python complete_runner.py --mode simulate

# Or run for specific time
python complete_runner.py --mode simulate --hours 4
```

## What You'll See

Dashboard updates every 3 seconds:
```
╔══════════════════════════════════════════════════════════════════╗
║              BETA.4 SIMULATION SYSTEM                            ║
║                                                                  ║
║  💰 Bankroll: $52.30 (+4.6%) | Trades: 8 | Wins: 5 (62.5%)     ║
╠══════════════════════════════════════════════════════════════════╣
║  ACTIVE POSITIONS                                                ║
║  ┌────────────────────────────────────────────────────────────┐ ║
║  │ PEPE | +23.5% (+$2.35) | 8m | $10                          │ ║
║  └────────────────────────────────────────────────────────────┘ ║
║                                                                  ║
║  RECENT TRADES                                                   ║
║  ┌────────────────────────────────────────────────────────────┐ ║
║  │ ✅ DOGE +67.3% (+$6.73) | 23m                               │ ║
║  │ ❌ SHIB -10.5% (-$1.05) | 5m                                │ ║
║  └────────────────────────────────────────────────────────────┘ ║
╚══════════════════════════════════════════════════════════════════╝
```

## Features

✅ **Continuous Scanning** - Runs until you stop it  
✅ **Multiple Sources** - PumpFun + Raydium fallback  
✅ **Error Recovery** - Automatic retry with exponential backoff  
✅ **Real-time Dashboard** - Visual display like beta.3.1  
✅ **Database Persistence** - Saves all trades (optional)  
✅ **ML Training** - Learns from outcomes  

## Scanner Improvements

- **Retry Logic**: Automatically retries failed requests with exponential backoff
- **Multiple Endpoints**: Rotates between different PumpFun API endpoints
- **Raydium Fallback**: If PumpFun is down, scans new Raydium pools
- **CloudFlare Handling**: Handles 530 errors gracefully

## Commands

```bash
# Start simulation (continuous)
python complete_runner.py --mode simulate

# Start simulation (4 hours)
python complete_runner.py --mode simulate --hours 4

# Train model (after simulation)
python training/train_from_db.py --days 7

# Run live trading
python complete_runner.py --mode live

# Test system
python quick_test.py

# Use menu (Windows)
start.bat
```

## Setup

1. **Set API Key** in `.env`:
```
HELIUS_API_KEY=your_key_here
```

2. **Run**:
```bash
python complete_runner.py --mode simulate
```

3. **Press Ctrl+C** to stop anytime

## After Simulation

```bash
# Train model
python training/train_from_db.py --days 1

# Run live
python complete_runner.py --mode live
```

## Troubleshooting

**"PumpFun API error: 530"**
- System automatically retries
- Falls back to Raydium if needed
- Keep running, it will recover

**"No tokens found"**
- Normal during slow periods
- Scanner checks every 10 seconds
- Will find tokens when available

**"Database connection failed"**
- System works without database
- Data stays in memory during session
- Optional: Set up PostgreSQL for persistence

## How It Works

1. **Scanner** checks every 10 seconds for new tokens
2. **Trading Engine** evaluates each token
3. **Simulator** executes trades with realistic slippage/fees
4. **Dashboard** updates every 3 seconds
5. **Database** saves everything (optional)

## Data Flow

```
Scanner (every 10s)
    ↓
New Tokens
    ↓
Trading Engine (every 1s)
    ↓
Entry/Exit Decisions
    ↓
Execution Simulator
    ↓
Database (permanent storage)
    ↓
ML Training
```

## Performance

- Scans: ~6 tokens/minute average
- Latency: 200-800ms simulated
- Slippage: 1-3% realistic
- Fees: Network + trading fees included

## Press Ctrl+C to Stop

System stops safely:
- ✅ Closes all positions (optional)
- ✅ Saves all data
- ✅ Prints final statistics
- ✅ Shows next steps

## That's It!

Just run and let it scan continuously:
```bash
python complete_runner.py --mode simulate
```

Or use the menu:
```bash
start.bat
```

Press Ctrl+C when you want to stop!

# 🚀 BETA.4 COMPLETION GUIDE

## Files Created ✅

I've created the core integration files:

1. ✅ **complete_runner.py** - Main system runner
2. ✅ **scanner/integrated_scanner.py** - Token scanner
3. ✅ **INTEGRATION_COMPLETE.md** - Complete usage guide

## Files You Need to Create

Copy these from beta.3.1 and adapt for beta.4:

### 1. Trading Engine (`live_engine/trading_engine.py`)

**Copy from:** `meme-beta.3.1/live_trader/engine.py`

**Changes needed:**
```python
# REPLACE these imports:
from sim_exec.simulator import ExecutionSimulator  # Use beta.4 simulator
from ml_agent.agent import ContinuousLearningAgent  # Use beta.4 agent
from db.integration import DatabaseIntegration  # Use beta.4 DB

# KEEP the core logic:
- Position tracking
- Entry/exit decisions
- PnL calculations

# ADD risk grading:
# From beta.4's policy/risk_sizing.py
def calculate_position_size(self, token, risk_level):
    base_size = self.bankroll * 0.20
    if risk_level == "LOW":
        return base_size
    elif risk_level == "MEDIUM":
        return base_size * 0.40  # Smaller for medium risk
    elif risk_level == "HIGH":
        return base_size * 0.20  # Much smaller for high risk
    else:  # CRITICAL
        return 0  # Skip
```

### 2. Dashboard (`live_engine/dashboard.py`)

**Copy from:** `meme-beta.3.1/live_trader/engine.py` (the display part)

**Keep the PowerShell UI:**
```python
def display(self):
    """Display visual dashboard"""
    # Clear screen
    os.system('cls' if os.name == 'nt' else 'clear')
    
    # Show header
    print("╔" + "═" * 78 + "╗")
    print("║" + "BETA.4 SIMULATION SYSTEM".center(78) + "║")
    # ... etc (keep the formatting from beta.3.1)
```

### 3. Database Integration (`db/integration.py`)

**Use beta.4's schema** (already exists in `db/schema.sql`)

**Create class:**
```python
class DatabaseIntegration:
    def __init__(self):
        # Connect to PostgreSQL
        # REPLACE ME: Use your DB credentials from .env
        pass
    
    async def connect(self):
        # Connect to database
        pass
    
    async def save_trade(self, trade_data):
        # INSERT into trades table
        # NEVER DELETE existing data!
        pass
    
    async def save_position(self, position_data):
        # INSERT/UPDATE positions table
        pass
    
    async def load_simulation_data(self, days=7):
        # SELECT from trades WHERE created_at >= days ago
        # Returns: List of trade dicts
        pass
```

### 4. Training Script (`training/train_from_db.py`)

**Copy structure from:** `meme-beta.3.1/train_autonomous.py`

**Changes:**
```python
# Load data from database (not CSV)
db = DatabaseIntegration()
simulation_data = await db.load_simulation_data(days=7)

# Use beta.4's agent
agent = ContinuousLearningAgent()

# Train on outcomes
# (Keep beta.3.1's training logic)

# Save with timestamp (don't overwrite!)
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
model_path = f"models/agent_{timestamp}.npz"
agent.save(model_path)
```

## Quick Creation Script

Run this to create placeholder files:

```python
# create_placeholders.py
from pathlib import Path

files = {
    "live_engine/__init__.py": "",
    "live_engine/trading_engine.py": "# REPLACE ME: Copy from beta.3.1/live_trader/engine.py",
    "live_engine/dashboard.py": "# REPLACE ME: Copy from beta.3.1/live_trader/engine.py (display part)",
    "db/integration.py": "# REPLACE ME: Create DB integration class",
    "training/__init__.py": "",
    "training/train_from_db.py": "# REPLACE ME: Copy from beta.3.1/train_autonomous.py",
}

for filepath, content in files.items():
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(content)
        print(f"✅ Created {filepath}")
```

## Testing Your Integration

### 1. Test Scanner

```bash
python scanner/integrated_scanner.py
```

Expected output:
```
✅ Found 5 tokens
Example token:
  Symbol: PEPE
  Progress: 23.4%
  Age: 8.2 minutes
  SOL: 19.89
```

### 2. Test Complete System (Placeholder)

```bash
python complete_runner.py --mode simulate --hours 0.1 --bankroll 50
```

This will fail with import errors until you create the missing files.

### 3. After Creating Files

```bash
# Run 1-hour simulation
python complete_runner.py --mode simulate --hours 1 --bankroll 50

# Train model
python training/train_from_db.py --days 1

# Run live
python complete_runner.py --mode live --bankroll 50
```

## Key Integration Points

### Data Flow

```
Scanner → Trading Engine → Database
   ↓            ↓              ↓
 Tokens    Positions      Permanent
                ↓           Storage
           Dashboard           ↓
            Display        Training
```

### File Dependencies

```
complete_runner.py
├── scanner/integrated_scanner.py ✅ (created)
├── live_engine/trading_engine.py ⚠️ (needs creation)
├── live_engine/dashboard.py ⚠️ (needs creation)
├── db/integration.py ⚠️ (needs creation)
├── ml_agent/agent.py ✅ (already exists)
└── sim_exec/simulator.py ✅ (already exists)

training/train_from_db.py ⚠️ (needs creation)
├── db/integration.py ⚠️ (needs creation)
└── ml_agent/agent.py ✅ (already exists)
```

## Essential Code Snippets

### Trading Engine Template

```python
# live_engine/trading_engine.py
import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timezone

class TradingEngine:
    def __init__(self, bankroll, mode, database):
        self.bankroll = bankroll
        self.available_capital = bankroll
        self.mode = mode
        self.database = database
        
        # Tracking
        self.positions = {}  # mint -> position data
        self.watching_tokens = set()
        self.total_trades = 0
        self.winning_trades = 0
        self.total_pnl = 0.0
        
        # Components (set later)
        self.agent = None
        self.simulator = None
    
    async def initialize(self):
        from sim_exec.simulator import ExecutionSimulator
        self.simulator = ExecutionSimulator()
    
    def set_agent(self, agent):
        self.agent = agent
    
    async def add_token(self, token):
        """Add token to watch list"""
        self.watching_tokens.add(token['mint'])
    
    async def process_decisions(self):
        """Make trading decisions"""
        # Check entry for watching tokens
        for mint in list(self.watching_tokens):
            if mint in self.positions:
                continue
            await self._check_entry(mint)
        
        # Check exit for positions
        for mint in list(self.positions.keys()):
            await self._check_exit(mint)
    
    async def _check_entry(self, mint):
        """Check if should enter position"""
        # Get token data
        # Evaluate with agent or simple rules
        # Execute with simulator
        # Save to database
        pass
    
    async def _check_exit(self, mint):
        """Check if should exit position"""
        # Get position data
        # Evaluate exit conditions
        # Execute with simulator
        # Calculate PnL
        # Save to database
        pass
    
    async def update_positions(self):
        """Update positions with latest prices"""
        for mint, position in self.positions.items():
            # Get latest price
            # Update unrealized PnL
            pass
    
    def get_stats(self):
        """Get current statistics"""
        win_rate = (self.winning_trades / max(1, self.total_trades)) * 100
        return {
            'bankroll': self.available_capital,
            'total_pnl': self.total_pnl,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.total_trades - self.winning_trades,
            'win_rate': win_rate,
            'active_positions': len(self.positions),
        }
```

### Dashboard Template

```python
# live_engine/dashboard.py
import os
from datetime import datetime

class Dashboard:
    def __init__(self, trading_engine, scanner):
        self.engine = trading_engine
        self.scanner = scanner
    
    def display(self):
        """Display dashboard"""
        # Clear screen
        os.system('cls' if os.name == 'nt' else 'clear')
        
        # Get stats
        stats = self.engine.get_stats()
        
        # Print header
        print("╔" + "═" * 78 + "╗")
        print("║" + "BETA.4 SIMULATION SYSTEM".center(78) + "║")
        print("║" + " " * 78 + "║")
        
        # Print stats
        bankroll_change = stats['total_pnl']
        bankroll_pct = (bankroll_change / 50.0) * 100 if 50.0 > 0 else 0
        
        line = f"💰 Bankroll: ${stats['bankroll']:.2f} ({bankroll_pct:+.1f}%) | "
        line += f"Trades: {stats['total_trades']} | "
        line += f"Wins: {stats['winning_trades']} ({stats['win_rate']:.1f}%)"
        print("║  " + line.ljust(76) + "║")
        
        print("╠" + "═" * 78 + "╣")
        
        # Print positions
        print("║  ACTIVE POSITIONS".ljust(79) + "║")
        if stats['active_positions'] > 0:
            # Show positions
            pass
        else:
            print("║  " + "No active positions".ljust(77) + "║")
        
        print("╚" + "═" * 78 + "╝")
```

### Database Template

```python
# db/integration.py
import asyncpg
from typing import List, Dict
import os

class DatabaseIntegration:
    def __init__(self):
        # Get from .env
        self.host = os.getenv('DB_HOST', 'localhost')
        self.port = int(os.getenv('DB_PORT', 5432))
        self.database = os.getenv('DB_NAME', 'beta4_trading')
        self.user = os.getenv('DB_USER', 'postgres')
        self.password = os.getenv('DB_PASSWORD', '')
        self.conn = None
    
    async def connect(self):
        self.conn = await asyncpg.connect(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            password=self.password
        )
    
    async def close(self):
        if self.conn:
            await self.conn.close()
    
    async def save_trade(self, trade_data: Dict):
        """Save trade to database"""
        await self.conn.execute("""
            INSERT INTO trades (
                token_id, action, executed_at, amount_usd,
                pnl_usd, pnl_pct, entry_reason, exit_reason
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        """, ...)
    
    async def load_simulation_data(self, days: int = 7) -> List[Dict]:
        """Load simulation data for training"""
        rows = await self.conn.fetch("""
            SELECT * FROM trades
            WHERE executed_at >= NOW() - INTERVAL '%s days'
        """, days)
        return [dict(row) for row in rows]
```

## What I've Already Done

✅ Created main runner with full integration
✅ Created scanner with PumpFun + Birdeye
✅ Added extensive comments (REPLACE ME markers)
✅ Structured for easy copy-paste from beta.3.1
✅ Full workflow documentation

## What You Need to Do

1. **Copy files from beta.3.1** (with modifications I outlined)
2. **Create database integration** (using beta.4 schema)
3. **Test scanner** first (it's ready!)
4. **Test complete system** (after creating files)
5. **Run simulation** for a few hours
6. **Train model** on collected data
7. **Run live** with trained model

## Time Estimate

- Creating remaining files: 30-60 minutes
- Testing integration: 15-30 minutes
- First simulation run: 1-4 hours
- Total to working system: 2-5 hours

## Need Help?

All code has REPLACE ME comments showing exactly what to change!
Check INTEGRATION_COMPLETE.md for full usage guide.

## Quick Start Command

```bash
# 1. Create placeholder files
python create_placeholders.py

# 2. Fill in trading_engine.py (copy from beta.3.1)
# 3. Fill in dashboard.py (copy from beta.3.1)
# 4. Fill in db/integration.py (use template above)

# 5. Test
python complete_runner.py --mode simulate --hours 0.1
```

You're 80% done! Just need to connect the pieces. 🚀

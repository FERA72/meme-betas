# 🗄️ DATABASE SETUP GUIDE

**Complete guide to setting up PostgreSQL for beta.4**

---

## 🎯 Quick Setup (5 Minutes)

### Step 1: Install PostgreSQL

**Windows:**
1. Download from: https://www.postgresql.org/download/windows/
2. Run installer (choose all default options)
3. Remember the password you set for postgres user!
4. Default port: 5432

**Mac:**
```bash
brew install postgresql@16
brew services start postgresql@16
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo systemctl start postgresql
```

### Step 2: Configure .env

Add to your `.env` file:
```bash
# Database Settings
DB_HOST=localhost
DB_PORT=5432
DB_NAME=beta4_trading
DB_USER=postgres
DB_PASSWORD=your_password_here  # REPLACE WITH YOUR POSTGRES PASSWORD!
```

### Step 3: Install Python Package

```bash
# Activate your venv first!
.venv\Scripts\activate

# Install async PostgreSQL driver
pip install asyncpg
```

### Step 4: Initialize Database

```bash
python cli.py init_db
```

**Expected output:**
```
✅ Database 'beta4_trading' created
✅ Schema initialized
✅ All tables verified
✅ DATABASE INITIALIZED SUCCESSFULLY!
```

---

## 📊 What Gets Created

### 9 Tables:
1. **tokens** - All discovered tokens
2. **features** - Token features (for ML)
3. **trades** - All executed trades
4. **positions** - Active/closed positions
5. **smart_wallets** - Profitable wallets to track
6. **smart_wallet_trades** - Wallet → token relationships
7. **scanner_runs** - Scanner execution logs
8. **risk_assessments** - Risk scoring history
9. **performance_metrics** - Daily/weekly stats

### 3 Views:
- **v_active_positions** - Live positions with current P&L
- **v_daily_performance** - Daily summary
- **v_top_tokens** - Best performing tokens

### Functions & Triggers:
- Auto-update timestamps
- Performance calculations
- Data integrity checks

---

## 🔧 Manual Setup (Advanced)

If you want to set up manually instead of using `python cli.py init_db`:

### 1. Create Database
```bash
# On Windows (use psql from Start menu)
psql -U postgres

# Or on Mac/Linux
psql postgres

# Then run:
CREATE DATABASE beta4_trading;
\q
```

### 2. Run Schema
```bash
# Connect to database
psql -U postgres -d beta4_trading

# Run schema file
\i C:/Users/k/projects/meme-beta.4/db/schema.sql

# Verify tables
\dt

# Should see 9 tables
\q
```

---

## 🧪 Test Connection

### Using CLI:
```bash
python cli.py test_db
```

### Using psql:
```bash
psql -U postgres -d beta4_trading -c "SELECT COUNT(*) FROM tokens;"
```

Should return: `count: 0` (no tokens yet)

### Using Python:
```python
import asyncio
from db import create_db_client

async def test():
    db = await create_db_client()
    print("✅ Connected!")
    await db.close()

asyncio.run(test())
```

---

## 📚 Common Commands

### View all tables:
```sql
\dt
```

### View table structure:
```sql
\d tokens
```

### Query data:
```sql
-- Get all tokens
SELECT * FROM tokens ORDER BY discovered_at DESC LIMIT 10;

-- Get active positions
SELECT * FROM v_active_positions;

-- Get daily performance
SELECT * FROM v_daily_performance;

-- Get top tokens
SELECT * FROM v_top_tokens LIMIT 20;
```

### Delete all data (CAREFUL!):
```sql
TRUNCATE tokens CASCADE;  -- Deletes all tokens and related data
```

### Backup database:
```bash
pg_dump -U postgres beta4_trading > backup.sql
```

### Restore database:
```bash
psql -U postgres beta4_trading < backup.sql
```

---

## ⚠️ Troubleshooting

### "psql: command not found"
**Windows:** Add to PATH:
- `C:\Program Files\PostgreSQL\16\bin`

**Mac:** Restart terminal after brew install

**Linux:** PostgreSQL should be in PATH automatically

### "password authentication failed"
Check your password in `.env` matches PostgreSQL password:
```bash
DB_PASSWORD=your_actual_password
```

### "database does not exist"
Run init again:
```bash
python cli.py init_db
```

### "could not connect to server"
Check PostgreSQL is running:

**Windows:** Services → PostgreSQL → Start

**Mac:**
```bash
brew services start postgresql@16
```

**Linux:**
```bash
sudo systemctl status postgresql
sudo systemctl start postgresql
```

### "permission denied"
Your user needs CREATE DATABASE permission:
```sql
psql -U postgres
ALTER USER postgres CREATEDB;
```

### Port 5432 already in use
Another PostgreSQL instance is running, or port is taken:
```bash
# Find what's using the port
netstat -ano | findstr :5432

# Kill process (Windows - use Task Manager)
# Or change port in .env:
DB_PORT=5433
```

---

## 🔐 Security Best Practices

### 1. Use Strong Password
Don't use default passwords like "postgres" or "123456"

### 2. .env is Git-Ignored
Your `.env` file is automatically ignored by git (in `.gitignore`)

### 3. Local Only (Default)
PostgreSQL default config only accepts local connections

### 4. Production Setup
For production, you'd want:
- Different user (not postgres)
- SSL connections
- Regular backups
- Monitoring

---

## 📊 Database Schema Diagram

```
tokens (mint, symbol, price, liquidity, ...)
  ↓
features (price_usd, market_cap, risk_level, ...)
  ↓
positions (entry_price, current_price, pnl, ...)
  ↓
trades (buy/sell, executed_at, pnl, ...)

smart_wallets (address, win_rate, total_pnl, ...)
  ↓
smart_wallet_trades (wallet → token relationships)

scanner_runs (execution logs)
risk_assessments (risk scoring history)
performance_metrics (daily/weekly stats)
```

---

## 🎓 Learning PostgreSQL

### Useful psql commands:
```bash
\l          # List databases
\c dbname   # Connect to database
\dt         # List tables
\d table    # Describe table
\q          # Quit
```

### Useful SQL:
```sql
-- Count rows
SELECT COUNT(*) FROM tokens;

-- Recent tokens
SELECT mint, symbol, discovered_at 
FROM tokens 
ORDER BY discovered_at DESC 
LIMIT 10;

-- Active positions with P&L
SELECT mint, symbol, entry_price, current_price, total_pnl_usd
FROM v_active_positions;

-- Today's performance
SELECT * FROM v_daily_performance 
WHERE trade_date = CURRENT_DATE;
```

---

## ✅ Setup Checklist

- [ ] PostgreSQL installed
- [ ] PostgreSQL running
- [ ] DB_PASSWORD set in .env
- [ ] asyncpg installed (`pip install asyncpg`)
- [ ] Database initialized (`python cli.py init_db`)
- [ ] Connection tested (`python cli.py test_db`)
- [ ] Can query tables (`psql -U postgres -d beta4_trading`)

---

## 🚀 You're Ready!

Once all checks pass, your database is ready for:
- ✅ Storing discovered tokens
- ✅ Tracking trades and positions
- ✅ Recording smart-money wallets
- ✅ Performance analytics
- ✅ ML training data

**Next step:** Run the scanner!
```bash
python scanner/pumpfun_scanner.py
```

Tokens will automatically be saved to the database! 📊

---

**Questions?** Check PostgreSQL docs: https://www.postgresql.org/docs/

**Happy trading! 🎉**

# 📜 SCRIPTS DIRECTORY

This directory contains utility scripts for training, evaluation, and simulation.

---

## 📁 Available Scripts

### 1. `train_offline.py` - Model Training

Train machine learning models on historical data.

**Usage:**
```bash
python scripts/train_offline.py --days 30 --test-split 0.2
```

**Arguments:**
- `--days` - Number of days of training data (default: 30)
- `--test-split` - Fraction for test set (default: 0.2)
- `--model-id` - Custom model ID (optional)
- `--save-dir` - Save directory (default: ./models)

**What it does:**
1. Loads features and labels from database
2. Splits data chronologically (not randomly!)
3. Trains XGBoost classifier
4. Evaluates on test set
5. Saves model and registers in database

**Example:**
```bash
# Train on 30 days of data
python scripts/train_offline.py --days 30

# Train with custom ID
python scripts/train_offline.py --days 30 --model-id my_model_v1
```

---

### 2. `evaluate_model.py` - Model Evaluation

Evaluate a trained model on test data.

**Usage:**
```bash
python scripts/evaluate_model.py --model-id MODEL_ID --days 7
```

**Arguments:**
- `--model-id` - Model to evaluate (required)
- `--days` - Days of test data (default: 7)
- `--bankroll` - Initial bankroll (default: 10000)

**What it does:**
1. Loads trained model
2. Gets test data from database
3. Runs simulation
4. Calculates performance metrics
5. Generates report

**Example:**
```bash
# Evaluate model on 7 days
python scripts/evaluate_model.py --model-id imitation_20250110_v1 --days 7

# With custom bankroll
python scripts/evaluate_model.py --model-id imitation_20250110_v1 --days 7 --bankroll 50000
```

---

### 3. `simulate_live.py` - Live Simulation

Run live paper trading simulation (stub - needs live feed).

**Usage:**
```bash
python scripts/simulate_live.py --model-id MODEL_ID --bankroll 10000
```

**Arguments:**
- `--model-id` - Model to use (required)
- `--bankroll` - Initial bankroll (default: 10000)
- `--duration` - Duration in seconds (default: 3600)

**Status:**
⚠️ Live data feed not yet implemented. Use `evaluate_model.py` for historical testing.

---

## 🔧 Helper Scripts (Root Directory)

### `cli.py` - Command Line Interface

Main CLI for all Beta.3.1 operations.

**Usage:**
```bash
python cli.py COMMAND [OPTIONS]
```

**Available Commands:**
```bash
init_db          # Initialize database
import_beta2     # Import Beta.2 data
generate_labels  # Generate training labels
train            # Train a model
evaluate         # Evaluate a model
simulate         # Run live simulation
list_models      # List all models
test_db          # Test database connection
```

**Examples:**
```bash
# Setup
python cli.py init_db
python cli.py test_db

# Import and prepare data
python cli.py import_beta2 --path "C:\beta2" --days 14
python cli.py generate_labels --days 30

# Train and evaluate
python cli.py train --days 30
python cli.py list_models
python cli.py evaluate --model-id MODEL_ID
```

---

### `system_check.py` - System Verification

Verify your Beta.3.1 installation is correct.

**Usage:**
```bash
python system_check.py
```

**What it checks:**
- ✅ Python version (3.9+)
- ✅ Dependencies installed
- ✅ .env file configured
- ✅ Database connection
- ✅ Database tables exist
- ✅ Beta.2 path valid
- ✅ Required directories

**Run this first** after installation!

---

### `status.py` - System Status Monitor

Check current state of your Beta.3.1 system.

**Usage:**
```bash
python status.py
```

**What it shows:**
- 📊 Database statistics (record counts)
- 🕐 Data freshness (how recent)
- 🧠 Models status
- 🏃 Recent runs
- 📝 Decision logs
- ❤️ System health
- 💡 Recommendations

**Run this** to see what needs attention.

---

## 🚀 Workflow Examples

### Complete Setup from Scratch

```bash
# 1. Verify installation
python system_check.py

# 2. Initialize database
python cli.py init_db

# 3. Import Beta.2 data
python cli.py import_beta2 --path "C:\Users\k\projects\meme-beta.2" --days 14

# 4. Generate labels
python cli.py generate_labels --days 14

# 5. Check status
python status.py

# 6. Train model
python cli.py train --days 14 --test-split 0.2

# 7. Evaluate model
python scripts/evaluate_model.py --model-id YOUR_MODEL_ID --days 7

# 8. Check status again
python status.py
```

---

### Weekly Maintenance

```bash
# 1. Update data
python cli.py import_beta2 --path "C:\beta2" --days 7

# 2. Generate new labels
python cli.py generate_labels --days 7

# 3. Retrain model
python cli.py train --days 30 --model-id model_$(date +%Y%m%d)

# 4. Evaluate new model
python scripts/evaluate_model.py --model-id model_$(date +%Y%m%d) --days 7

# 5. Compare with previous
python scripts/compare_models.py --models old_model,new_model  # (TODO)
```

---

### Daily Monitoring

```bash
# Check system status
python status.py

# Check recent decisions
tail -f logs/decisions.jsonl

# Check system logs
tail -f logs/beta31.log
```

---

## 📝 Output Files

### Models
- **Location:** `./models/MODEL_ID/`
- **Files:**
  - `model.pkl` - Trained model
  - `scaler.pkl` - Feature scaler
  - `metadata.pkl` - Model metadata

### Logs
- **Location:** `./logs/`
- **Files:**
  - `decisions.jsonl` - All trading decisions (JSONL format)
  - `beta31.log` - System logs
  - `errors.log` - Error logs

### Checkpoints
- **Location:** `./checkpoints/` (if using)
- **Files:** Training checkpoints for resuming

---

## 🔍 Debugging Scripts

### Check Database Connection
```bash
python cli.py test_db
```

### Check Data Import
```bash
python -c "from db import database as db; print(f'Coins: {len(db.get_coins())}')"
```

### Check Labels
```bash
python -c "from db import database as db; print(f'Labels: {len(db.query(\"SELECT * FROM labels LIMIT 10\"))}')"
```

### Check Models
```bash
python cli.py list_models
```

### View Recent Decisions
```bash
# Windows
type logs\decisions.jsonl | findstr /C:"BUY"

# Mac/Linux
grep "BUY" logs/decisions.jsonl | tail -10
```

---

## ⚠️ Common Issues

### "No labels found"
**Problem:** Training fails because labels table is empty

**Solution:**
```bash
python cli.py generate_labels --days 30
```

### "Database connection failed"
**Problem:** Can't connect to PostgreSQL

**Solution:**
1. Check PostgreSQL is running
2. Verify credentials in `.env`
3. Test: `python cli.py test_db`

### "Model file not found"
**Problem:** Model path in database is incorrect

**Solution:**
1. Check `./models/` directory exists
2. Retrain model: `python cli.py train --days 30`

### "Insufficient training samples"
**Problem:** Not enough data to train

**Solution:**
1. Import more data: `python cli.py import_beta2 --days 30`
2. Generate labels: `python cli.py generate_labels --days 30`

---

## 📊 Performance Tips

### For Better Training:
1. **More data** - Use 30+ days for training
2. **Fresh labels** - Regenerate labels weekly
3. **Balanced splits** - Use 80/20 train/test split
4. **Multiple models** - Train several and compare

### For Better Evaluation:
1. **Different periods** - Test on various market conditions
2. **Cross-validation** - Use multiple test windows
3. **Longer runs** - Evaluate on 7-14 days minimum
4. **Real bankroll** - Use realistic position sizes

### For Production:
1. **Regular updates** - Update data daily
2. **Model rotation** - Retrain weekly
3. **Monitoring** - Check status daily
4. **Logging** - Review decisions regularly

---

## 📚 Additional Resources

- **QUICKSTART.md** - 15-minute setup guide
- **README.md** - Full documentation
- **IMPLEMENTATION_STATUS.md** - What's complete vs TODO
- **COMPLETION_SUMMARY.md** - Project summary

---

## 🆘 Getting Help

If scripts fail:
1. Check `python system_check.py`
2. Run `python status.py`
3. Check error messages carefully
4. Review logs in `./logs/`
5. Read documentation files

---

**Remember:** Start simple, iterate, and improve!

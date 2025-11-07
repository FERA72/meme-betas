"""
STATUS MONITOR - Check Beta.3.1 System Status

This script shows the current state of your Beta.3.1 system.

USAGE:
    python status.py
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from datetime import datetime, timedelta
from db import database as db


def print_header(text):
    """Print section header."""
    print(f"\n{'=' * 70}")
    print(f"  {text}")
    print(f"{'=' * 70}")


def check_database_status():
    """Check database connectivity and data."""
    print_header("DATABASE STATUS")
    
    try:
        # Test connection
        if not db.test_connection():
            print("❌ Database connection failed")
            return False
        
        print("✅ Database connection: OK")
        
        # Count records in each table
        tables = ['coins', 'features', 'labels', 'trades', 'runs', 'models']
        
        print("\nTable Statistics:")
        for table in tables:
            try:
                count_query = f"SELECT COUNT(*) as count FROM {table}"
                result = db.query(count_query, fetch_one=True)
                count = result['count'] if result else 0
                print(f"  {table:15s}: {count:,} records")
            except:
                print(f"  {table:15s}: ERROR")
        
        return True
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False


def check_data_freshness():
    """Check how recent the data is."""
    print_header("DATA FRESHNESS")
    
    try:
        # Check latest coin
        latest_coin_query = "SELECT MAX(last_updated) as latest FROM coins"
        result = db.query(latest_coin_query, fetch_one=True)
        
        if result and result['latest']:
            latest = result['latest']
            age = datetime.now() - latest
            
            print(f"Latest coin update: {latest}")
            print(f"Data age: {age.days} days, {age.seconds//3600} hours ago")
            
            if age.days > 7:
                print("⚠️  Data is over 7 days old - consider updating")
            elif age.days > 1:
                print("⚠️  Data is over 1 day old")
            else:
                print("✅ Data is fresh")
        else:
            print("❌ No coin data found")
        
        # Check features
        latest_feature_query = "SELECT MAX(timestamp) as latest FROM features"
        result = db.query(latest_feature_query, fetch_one=True)
        
        if result and result['latest']:
            latest = result['latest']
            age = datetime.now() - latest
            print(f"\nLatest feature: {latest}")
            print(f"Feature age: {age.days} days, {age.seconds//3600} hours ago")
        
        # Check labels
        latest_label_query = "SELECT MAX(created_at) as latest FROM labels"
        result = db.query(latest_label_query, fetch_one=True)
        
        if result and result['latest']:
            latest = result['latest']
            age = datetime.now() - latest
            print(f"\nLatest label: {latest}")
            print(f"Label age: {age.days} days, {age.seconds//3600} hours ago")
        else:
            print("\n⚠️  No labels found - run: python cli.py generate_labels --days 30")
        
    except Exception as e:
        print(f"Error checking data freshness: {e}")


def check_models_status():
    """Check trained models."""
    print_header("MODELS STATUS")
    
    try:
        models = db.get_all_models()
        
        if not models:
            print("❌ No models found")
            print("\nTrain a model:")
            print("  python cli.py train --days 30")
            return
        
        print(f"✅ Found {len(models)} models\n")
        
        # Show each model
        for model in models:
            print(f"📦 {model['model_id']}")
            print(f"   Type: {model['model_type']}")
            print(f"   Trained: {model['trained_on']}")
            
            if model.get('test_accuracy'):
                print(f"   Test Accuracy: {model['test_accuracy']:.1%}")
            
            print(f"   Status: {model['status']}")
            
            # Check model file exists
            if model.get('model_path'):
                model_path = Path(model['model_path'])
                if model_path.exists():
                    print(f"   ✅ Model file exists")
                else:
                    print(f"   ❌ Model file missing!")
            
            print()
        
        # Show active models
        active_models = [m for m in models if m['status'] == 'ACTIVE']
        print(f"Active models: {len(active_models)}/{len(models)}")
        
    except Exception as e:
        print(f"Error checking models: {e}")


def check_recent_runs():
    """Check recent simulation runs."""
    print_header("RECENT RUNS")
    
    try:
        # Get runs from last 7 days
        cutoff = datetime.now() - timedelta(days=7)
        recent_runs_query = """
            SELECT * FROM runs 
            WHERE start_time >= %s 
            ORDER BY start_time DESC 
            LIMIT 10
        """
        
        runs = db.query(recent_runs_query, (cutoff,))
        
        if not runs:
            print("No recent runs found")
            print("\nRun an evaluation:")
            print("  python scripts/evaluate_model.py --model-id MODEL_ID --days 7")
            return
        
        print(f"Found {len(runs)} runs in last 7 days\n")
        
        for run in runs[:5]:  # Show top 5
            print(f"🏃 {run['run_id']}")
            print(f"   Type: {run['run_type']}")
            print(f"   Started: {run['start_time']}")
            print(f"   Status: {run['status']}")
            
            if run.get('net_pnl'):
                pnl_symbol = "🟢" if run['net_pnl'] > 0 else "🔴"
                print(f"   {pnl_symbol} PnL: ${run['net_pnl']:,.2f} ({run.get('net_pnl_pct', 0)*100:+.2f}%)")
            
            if run.get('total_trades'):
                print(f"   Trades: {run['total_trades']} (Win rate: {run.get('win_rate', 0)*100:.1f}%)")
            
            print()
        
    except Exception as e:
        print(f"Error checking runs: {e}")


def check_decision_logs():
    """Check decision logs."""
    print_header("DECISION LOGS")
    
    try:
        log_file = Path("logs/decisions.jsonl")
        
        if not log_file.exists():
            print("No decision logs found")
            print("\nLogs will be created when you run simulations")
            return
        
        # Count lines in log file
        with open(log_file, 'r') as f:
            lines = f.readlines()
        
        print(f"✅ Log file exists: {log_file}")
        print(f"   Total decisions logged: {len(lines)}")
        
        # Show file size
        size_mb = log_file.stat().st_size / (1024 * 1024)
        print(f"   File size: {size_mb:.2f} MB")
        
        # Show last modified
        mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
        age = datetime.now() - mtime
        print(f"   Last modified: {mtime} ({age.seconds//60} minutes ago)")
        
        # Parse recent decisions
        if len(lines) > 0:
            import json
            
            # Count decision types
            buys = sells = holds = 0
            
            for line in lines[-100:]:  # Last 100 decisions
                try:
                    decision = json.loads(line)
                    action = decision.get('action', '').upper()
                    
                    if action == 'BUY':
                        buys += 1
                    elif action == 'SELL':
                        sells += 1
                    elif action == 'HOLD':
                        holds += 1
                except:
                    continue
            
            print(f"\n   Last 100 decisions:")
            print(f"     BUY:  {buys}")
            print(f"     SELL: {sells}")
            print(f"     HOLD: {holds}")
        
    except Exception as e:
        print(f"Error checking logs: {e}")


def check_system_health():
    """Overall system health check."""
    print_header("SYSTEM HEALTH")
    
    checks = []
    
    # Check database
    if db.test_connection():
        checks.append(("Database", "✅"))
    else:
        checks.append(("Database", "❌"))
    
    # Check data exists
    coins = db.query("SELECT COUNT(*) as count FROM coins", fetch_one=True)
    if coins and coins['count'] > 0:
        checks.append(("Has Data", "✅"))
    else:
        checks.append(("Has Data", "❌"))
    
    # Check labels exist
    labels = db.query("SELECT COUNT(*) as count FROM labels", fetch_one=True)
    if labels and labels['count'] > 0:
        checks.append(("Has Labels", "✅"))
    else:
        checks.append(("Has Labels", "⚠️"))
    
    # Check models exist
    models = db.get_all_models()
    if models:
        checks.append(("Has Models", "✅"))
    else:
        checks.append(("Has Models", "❌"))
    
    # Check logs directory
    if Path("logs").exists():
        checks.append(("Logs Directory", "✅"))
    else:
        checks.append(("Logs Directory", "⚠️"))
    
    # Check models directory
    if Path("models").exists():
        checks.append(("Models Directory", "✅"))
    else:
        checks.append(("Models Directory", "⚠️"))
    
    # Print results
    for check_name, status in checks:
        print(f"  {check_name:20s}: {status}")
    
    # Overall status
    passed = sum(1 for _, status in checks if status == "✅")
    total = len(checks)
    
    print(f"\nOverall: {passed}/{total} checks passed")
    
    if passed == total:
        print("🎉 System is healthy!")
    elif passed >= total * 0.7:
        print("⚠️  System mostly healthy, some warnings")
    else:
        print("❌ System needs attention")


def show_recommendations():
    """Show recommendations based on system state."""
    print_header("RECOMMENDATIONS")
    
    recommendations = []
    
    # Check if labels exist
    labels = db.query("SELECT COUNT(*) as count FROM labels", fetch_one=True)
    if not labels or labels['count'] == 0:
        recommendations.append(
            "Generate labels:\n"
            "  python cli.py generate_labels --days 30"
        )
    
    # Check if models exist
    models = db.get_all_models()
    if not models:
        recommendations.append(
            "Train your first model:\n"
            "  python cli.py train --days 30"
        )
    
    # Check data freshness
    latest_coin_query = "SELECT MAX(last_updated) as latest FROM coins"
    result = db.query(latest_coin_query, fetch_one=True)
    if result and result['latest']:
        age = datetime.now() - result['latest']
        if age.days > 7:
            recommendations.append(
                "Update data (>7 days old):\n"
                "  python cli.py import_beta2 --path \"YOUR_PATH\" --days 14"
            )
    
    # Check if any runs exist
    runs = db.query("SELECT COUNT(*) as count FROM runs", fetch_one=True)
    if not runs or runs['count'] == 0:
        if models:
            recommendations.append(
                "Run your first evaluation:\n"
                f"  python scripts/evaluate_model.py --model-id {models[0]['model_id']} --days 7"
            )
    
    if recommendations:
        print("\n📋 Suggested Next Steps:\n")
        for i, rec in enumerate(recommendations, 1):
            print(f"{i}. {rec}\n")
    else:
        print("\n✅ System is up to date!")
        print("\nKeep improving:")
        print("  - Train more models with different parameters")
        print("  - Evaluate on different time periods")
        print("  - Analyze decision logs for insights")


def main():
    """Main status check."""
    
    print("=" * 70)
    print("  🔍 BETA.3.1 STATUS MONITOR")
    print("=" * 70)
    print(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    try:
        check_database_status()
        check_data_freshness()
        check_models_status()
        check_recent_runs()
        check_decision_logs()
        check_system_health()
        show_recommendations()
        
        print("\n" + "=" * 70)
        print("  ✅ STATUS CHECK COMPLETE")
        print("=" * 70)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        return 1
    except Exception as e:
        print(f"\n❌ Error during status check: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

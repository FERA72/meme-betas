# check_data.py
"""Quick script to check what data we have"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from db import database as db

print("=" * 60)
print("CHECKING DATABASE DATA")
print("=" * 60)

try:
    conn = db.get_connection()
    cursor = conn.cursor()
    
    # Check token_features
    cursor.execute("SELECT COUNT(*) FROM token_features")
    features_count = cursor.fetchone()[0]
    print(f"\n✅ token_features: {features_count} rows")
    
    # Check simulation_outcomes
    cursor.execute("SELECT COUNT(*) FROM simulation_outcomes")
    outcomes_count = cursor.fetchone()[0]
    print(f"✅ simulation_outcomes: {outcomes_count} rows")
    
    # Check coins
    cursor.execute("SELECT COUNT(*) FROM coins")
    coins_count = cursor.fetchone()[0]
    print(f"✅ coins: {coins_count} rows")
    
    # Show sample
    if features_count > 0:
        cursor.execute("""
            SELECT c.symbol, tf.score, tf.created_at 
            FROM token_features tf
            JOIN coins c ON c.id = tf.coin_id
            ORDER BY tf.created_at DESC
            LIMIT 5
        """)
        print(f"\n📊 Latest scanned tokens:")
        for row in cursor.fetchall():
            print(f"   {row[0]} - Score: {row[1]:.1f} - {row[2]}")
    
    if outcomes_count > 0:
        cursor.execute("""
            SELECT c.symbol, so.pnl_pct, so.exit_reason
            FROM simulation_outcomes so
            JOIN coins c ON c.id = so.coin_id
            ORDER BY so.created_at DESC
            LIMIT 5
        """)
        print(f"\n💰 Latest trade outcomes:")
        for row in cursor.fetchall():
            print(f"   {row[0]} - PnL: {row[1]:.1f}% - {row[2]}")
    
    print("\n" + "=" * 60)
    print("RESULT:")
    if features_count > 0 and outcomes_count > 0:
        print("✅ YOU HAVE DATA! Training should work now.")
        print("\nRun: python cli.py train --days 1")
    elif features_count > 0:
        print("⚠️  You have scanned tokens but no trade outcomes yet.")
        print("Keep running the simulation to get outcomes!")
    else:
        print("❌ No data yet. Keep running the simulation!")
    print("=" * 60)
    
    cursor.close()
    conn.close()
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()

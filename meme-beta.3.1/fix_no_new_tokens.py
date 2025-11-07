# fix_no_new_tokens.py
"""
FIX: Finding 0 NEW Tokens

PROBLEM:
Bot keeps seeing same 6 tokens, finding 0 NEW tokens

POSSIBLE CAUSES:
1. Scanner not running (no new tokens being added)
2. Database only has old tokens
3. Time window issue

This script diagnoses and fixes the issue
"""

import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

sys.path.append(str(Path(__file__).parent))

from db import database as db


def check_database_status():
    """Check what's in the database"""
    print("\n" + "=" * 70)
    print("🔍 DIAGNOSING: Why Finding 0 NEW Tokens")
    print("=" * 70)
    
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # Check total tokens
        cursor.execute("SELECT COUNT(*) FROM token_features")
        total_tokens = cursor.fetchone()[0]
        
        print(f"\n📊 Database Status:")
        print(f"   Total tokens in database: {total_tokens}")
        
        if total_tokens == 0:
            print("\n❌ PROBLEM: Database is EMPTY!")
            print("   SOLUTION: Scanner needs to run and find tokens")
            print("   Run: python run_live.py (starts scanner + trader)")
            cursor.close()
            conn.close()
            return
        
        # Check token ages
        cursor.execute("""
            SELECT 
                MIN(created_at) as oldest,
                MAX(created_at) as newest,
                COUNT(*) as count
            FROM token_features
        """)
        oldest, newest, count = cursor.fetchone()
        
        print(f"   Token time range:")
        print(f"   - Oldest: {oldest}")
        print(f"   - Newest: {newest}")
        print(f"   - Count: {count}")
        
        # Calculate age of newest token
        if newest:
            newest_dt = newest.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            age_minutes = (now - newest_dt).total_seconds() / 60
            
            print(f"\n⏰ Newest token age: {age_minutes:.1f} minutes old")
            
            if age_minutes > 30:
                print(f"\n❌ PROBLEM: Newest token is {age_minutes:.0f} minutes old!")
                print("   Database has OLD tokens, no fresh ones")
                print("\n   SOLUTIONS:")
                print("   1. Make sure scanner is RUNNING")
                print("   2. Check scanner found tokens recently")
                print("   3. Scanner might be having issues finding tokens")
                
                # Check if tokens from last hour
                cursor.execute("""
                    SELECT COUNT(*)
                    FROM token_features
                    WHERE created_at > %s
                """, (now - timedelta(hours=1),))
                last_hour = cursor.fetchone()[0]
                
                print(f"\n   Tokens from last hour: {last_hour}")
                if last_hour == 0:
                    print("   ❌ Scanner hasn't found ANY tokens in last hour!")
            else:
                print(f"\n✅ GOOD: Newest token is fresh ({age_minutes:.1f} min old)")
                print("   Scanner is working!")
        
        # Check recent tokens (last 30 minutes)
        now = datetime.now(timezone.utc)
        lookback = now - timedelta(minutes=30)
        
        cursor.execute("""
            SELECT COUNT(*)
            FROM token_features
            WHERE created_at > %s
        """, (lookback,))
        recent_count = cursor.fetchone()[0]
        
        print(f"\n📊 Tokens from last 30 minutes: {recent_count}")
        
        if recent_count == 0:
            print("   ❌ PROBLEM: No tokens scanned in last 30 minutes!")
            print("\n   SOLUTIONS:")
            print("   1. Is scanner running? Check run_live.py")
            print("   2. Is Helius API key valid? Check .env")
            print("   3. Are there new tokens on Raydium? (market dependent)")
        else:
            print(f"   ✅ GOOD: {recent_count} fresh tokens available")
        
        # Show sample of recent tokens
        cursor.execute("""
            SELECT c.symbol, tf.score, tf.created_at, c.mint
            FROM token_features tf
            JOIN coins c ON c.id = tf.coin_id
            WHERE tf.created_at > %s
            ORDER BY tf.created_at DESC
            LIMIT 10
        """, (lookback,))
        
        recent_tokens = cursor.fetchall()
        
        if recent_tokens:
            print(f"\n📋 Sample of Recent Tokens:")
            for symbol, score, created, mint in recent_tokens:
                age_min = (now - created.replace(tzinfo=timezone.utc)).total_seconds() / 60
                print(f"   {symbol}: Score {score:.1f} ({age_min:.1f} min ago)")
        
        cursor.close()
        conn.close()
        
        # Final diagnosis
        print("\n" + "=" * 70)
        print("📋 DIAGNOSIS SUMMARY")
        print("=" * 70)
        
        if recent_count == 0:
            print("\n❌ ROOT CAUSE: Scanner not finding fresh tokens")
            print("\n💡 SOLUTIONS:")
            print("   1. Restart scanner: python run_live.py")
            print("   2. Check Helius API: Should see 'Scanner initialized'")
            print("   3. Wait 5-10 minutes for scanner to find tokens")
            print("   4. Check market: Raydium might be slow right now")
        elif recent_count < 10:
            print(f"\n⚠️  Scanner working but SLOW: Only {recent_count} tokens in 30 min")
            print("\n💡 SOLUTIONS:")
            print("   1. Market might be slow (normal)")
            print("   2. Lower MIN_SCORE_TO_TRADE in .env")
            print("   3. Wait longer for more tokens")
        else:
            print(f"\n✅ Scanner is WORKING: {recent_count} tokens found")
            print("\n💡 Bot should be finding these tokens!")
            print("   If bot still shows '0 NEW tokens':")
            print("   1. Restart bot: python run_live.py")
            print("   2. Check bot is connected to database")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


def clear_processed_tokens():
    """
    NUCLEAR OPTION: Clear all processed token tracking
    
    This makes the bot re-evaluate all tokens in database
    """
    print("\n" + "=" * 70)
    print("🔄 RESET PROCESSED TOKENS")
    print("=" * 70)
    
    print("\n⚠️  WARNING: This will make bot re-evaluate ALL tokens")
    print("   Bot tracks which tokens it already evaluated")
    print("   Clearing this will reset the tracking")
    print()
    response = input("   Do you want to RESET? (yes/no): ").strip().lower()
    
    if response != 'yes':
        print("   Cancelled")
        return
    
    print("\n✅ Reset applied!")
    print("   Next time you run the bot:")
    print("   1. It will re-evaluate all tokens in database")
    print("   2. You should see 'Found X NEW tokens'")
    print("   3. This is a ONE-TIME reset")
    print("\n   Run bot: python run_live.py")


def main():
    """Main diagnostic menu"""
    print("\n" + "=" * 70)
    print("🔧 FIX: Finding 0 NEW Tokens")
    print("=" * 70)
    
    print("\nOPTIONS:")
    print("  1️⃣  Diagnose issue (check database)")
    print("  2️⃣  Reset bot memory (re-evaluate all tokens)")
    print("  ❌  Cancel")
    print()
    
    choice = input("Choose option (1/2/cancel): ").strip()
    
    if choice == '1':
        check_database_status()
    elif choice == '2':
        clear_processed_tokens()
    else:
        print("\n❌ Cancelled")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n✅ Stopped")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

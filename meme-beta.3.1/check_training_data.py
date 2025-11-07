"""
DATA DIAGNOSTICS - Check your training data quality

This script helps you understand why training might fail.
Run this BEFORE training to check your data.

USAGE:
    python check_training_data.py --days 1
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

import argparse
from datetime import datetime, timedelta
import pandas as pd
from db import database as db


def check_training_data(days: int = 1):
    """
    Check if you have enough training data and diagnose issues
    """
    print("=" * 80)
    print("🔍 TRAINING DATA DIAGNOSTICS")
    print("=" * 80)
    
    # Calculate time range
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)
    
    print(f"\n📅 Time Range:")
    print(f"   From: {start_time}")
    print(f"   To: {end_time}")
    print(f"   Duration: {days} days")
    
    # =========================================================================
    # CHECK FEATURES
    # =========================================================================
    print(f"\n{'='*80}")
    print("1️⃣  CHECKING FEATURES (token_features table)")
    print("=" * 80)
    
    features_query = """
        SELECT 
            tf.*,
            c.mint,
            c.symbol,
            tf.created_at as timestamp
        FROM token_features tf
        JOIN coins c ON c.id = tf.coin_id
        WHERE tf.created_at >= %s AND tf.created_at <= %s
        ORDER BY tf.created_at ASC
    """
    
    features = db.query(features_query, (start_time, end_time))
    
    if not features:
        print("❌ NO FEATURES FOUND!")
        print("   You need to run the scanner and feature engineer first.")
        return
    
    features_df = pd.DataFrame(features)
    print(f"✅ Found {len(features_df)} feature records")
    print(f"   Unique tokens: {features_df['mint'].nunique()}")
    print(f"   Time range: {features_df['timestamp'].min()} to {features_df['timestamp'].max()}")
    print(f"\n   Sample mints:")
    for mint in features_df['mint'].unique()[:5]:
        count = len(features_df[features_df['mint'] == mint])
        print(f"      {mint[:8]}... ({count} records)")
    
    # =========================================================================
    # CHECK LABELS
    # =========================================================================
    print(f"\n{'='*80}")
    print("2️⃣  CHECKING LABELS (simulation_outcomes table)")
    print("=" * 80)
    
    labels_query = """
        SELECT 
            so.*,
            c.mint,
            c.symbol,
            so.entry_time as timestamp
        FROM simulation_outcomes so
        JOIN coins c ON c.id = so.coin_id
        WHERE so.entry_time >= %s AND so.entry_time <= %s
        ORDER BY so.entry_time ASC
    """
    
    labels = db.query(labels_query, (start_time, end_time))
    
    if not labels:
        print("❌ NO LABELS FOUND!")
        print("   You need to run live trading simulation to generate outcomes.")
        print("   Try: python run_live.py")
        return
    
    labels_df = pd.DataFrame(labels)
    print(f"✅ Found {len(labels_df)} label records (simulation outcomes)")
    print(f"   Unique tokens: {labels_df['mint'].nunique()}")
    print(f"   Time range: {labels_df['timestamp'].min()} to {labels_df['timestamp'].max()}")
    print(f"\n   Sample mints:")
    for mint in labels_df['mint'].unique()[:5]:
        count = len(labels_df[labels_df['mint'] == mint])
        pnl = labels_df[labels_df['mint'] == mint]['pnl_pct'].mean()
        print(f"      {mint[:8]}... ({count} trades, avg PnL: {pnl:+.1f}%)")
    
    # =========================================================================
    # CHECK OVERLAP
    # =========================================================================
    print(f"\n{'='*80}")
    print("3️⃣  CHECKING OVERLAP")
    print("=" * 80)
    
    common_mints = set(features_df['mint']) & set(labels_df['mint'])
    print(f"   Common tokens: {len(common_mints)}")
    
    if len(common_mints) == 0:
        print("   ❌ NO COMMON TOKENS!")
        print("   Features and labels don't share any tokens.")
        print("   This means you're scanning different tokens than you're trading.")
        return
    
    print(f"   ✅ {len(common_mints)} tokens appear in both datasets")
    
    # =========================================================================
    # CHECK TIME ALIGNMENT
    # =========================================================================
    print(f"\n{'='*80}")
    print("4️⃣  CHECKING TIME ALIGNMENT")
    print("=" * 80)
    
    # For common mints, check time differences
    print(f"\n   Analyzing time gaps for common tokens...")
    
    features_df['timestamp'] = pd.to_datetime(features_df['timestamp'])
    labels_df['timestamp'] = pd.to_datetime(labels_df['timestamp'])
    
    min_gaps = []
    for mint in list(common_mints)[:10]:  # Check first 10
        feat_times = features_df[features_df['mint'] == mint]['timestamp'].values
        label_times = labels_df[labels_df['mint'] == mint]['timestamp'].values
        
        if len(feat_times) > 0 and len(label_times) > 0:
            # Find minimum time gap
            for lt in label_times:
                diffs = [abs((pd.to_datetime(ft) - pd.to_datetime(lt)).total_seconds() / 60) 
                        for ft in feat_times]
                if diffs:
                    min_gaps.append(min(diffs))
    
    if min_gaps:
        avg_gap = sum(min_gaps) / len(min_gaps)
        min_gap = min(min_gaps)
        max_gap = max(min_gaps)
        
        print(f"   Time gaps (minutes):")
        print(f"      Minimum: {min_gap:.1f} min")
        print(f"      Average: {avg_gap:.1f} min")
        print(f"      Maximum: {max_gap:.1f} min")
        
        if avg_gap > 60:
            print(f"   ⚠️  WARNING: Large time gaps detected!")
            print(f"      Training will use 120-minute tolerance window.")
        elif avg_gap > 30:
            print(f"   ⚠️  Moderate time gaps. Using 60-minute window.")
        else:
            print(f"   ✅ Time alignment looks good!")
    
    # =========================================================================
    # ESTIMATE TRAINING SAMPLES
    # =========================================================================
    print(f"\n{'='*80}")
    print("5️⃣  TRAINING DATA ESTIMATE")
    print("=" * 80)
    
    # Try merge with different tolerances
    tolerances = [5, 15, 30, 60, 120]
    
    features_df = features_df.sort_values('timestamp')
    labels_df = labels_df.sort_values('timestamp')
    
    print(f"\n   Testing different time windows:")
    best_match = 0
    best_tol = 0
    
    for tol in tolerances:
        merged = pd.merge_asof(
            labels_df,
            features_df,
            on='timestamp',
            by='mint',
            direction='nearest',
            tolerance=pd.Timedelta(f'{tol} minutes')
        )
        merged = merged.dropna(subset=['coin_id_y'])
        matches = len(merged)
        
        status = "✅" if matches >= 10 else "⚠️" if matches >= 5 else "❌"
        print(f"      {tol:3d} minutes: {matches:3d} matches {status}")
        
        if matches > best_match:
            best_match = matches
            best_tol = tol
    
    # =========================================================================
    # FINAL VERDICT
    # =========================================================================
    print(f"\n{'='*80}")
    print("📊 VERDICT")
    print("=" * 80)
    
    if best_match >= 20:
        print(f"\n✅ GOOD TO TRAIN!")
        print(f"   You have {best_match} training samples")
        print(f"   Recommended window: {best_tol} minutes")
        print(f"\n   Run: python cli.py train --days {days}")
    elif best_match >= 10:
        print(f"\n⚠️  MARGINAL DATA")
        print(f"   You have {best_match} training samples (minimum is 10)")
        print(f"   Training will work but model may not be very accurate")
        print(f"   Recommend collecting more data first")
        print(f"\n   You can try: python cli.py train --days {days}")
    else:
        print(f"\n❌ NOT ENOUGH DATA")
        print(f"   Only {best_match} training samples (need at least 10)")
        print(f"\n   Solutions:")
        print(f"   1. Run live trading longer: python run_live.py")
        print(f"   2. Use more days: python check_training_data.py --days 7")
        print(f"   3. Check that scanner and trader are running together")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Check training data quality')
    parser.add_argument('--days', type=int, default=1, help='Days of data to check')
    args = parser.parse_args()
    
    check_training_data(days=args.days)

"""
DATA MANAGER MODULE - ETL (Extract, Transform, Load)

This module handles reading Beta.2's stored data and importing it into Beta.3.1's database.

KEY RESPONSIBILITIES:
1. Connect to Beta.2's data storage (files, database, or memory)
2. Extract coin discoveries, scores, and market metrics
3. Transform data into time-series format with proper timestamps
4. Load data into Beta.3.1's PostgreSQL database
5. Maintain data integrity and handle duplicates

IMPORTANT: All data must be timestamped correctly to preserve causality!
"""

import os
import json
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

# For loading environment variables
from dotenv import load_dotenv

# For database operations
import psycopg2
from psycopg2.extras import execute_batch

# For data manipulation
import pandas as pd
import numpy as np

# Load environment variables from .env file
load_dotenv()


class Beta2DataExtractor:
    """
    Extracts data from Beta.2's storage system.
    
    Beta.2 currently uses in-memory storage, but we'll design this
    to handle file-based logs or a future database.
    """
    
    def __init__(self, beta2_path: str):
        """
        Initialize the extractor.
        
        Args:
            beta2_path: Path to Beta.2 installation directory
                       (e.g., "C:\\Users\\k\\projects\\meme-beta.2")
        """
        # Path to Beta.2 directory
        self.beta2_path = Path(beta2_path)
        
        # Check if path exists
        if not self.beta2_path.exists():
            raise FileNotFoundError(f"Beta.2 path not found: {beta2_path}")
        
        print(f"✅ Connected to Beta.2 at: {self.beta2_path}")
    
    def extract_from_logs(self, days: int = 7) -> List[Dict[str, Any]]:
        """
        Extract coin data from Beta.2's ML-ready logs.
        
        Beta.2 saves logs in JSONL format (one JSON per line).
        Each log contains: mint, timestamp, score, features, safety_results
        
        Args:
            days: Number of days of historical data to extract
            
        Returns:
            List of coin records
        """
        # IMPORTANT: This assumes Beta.2 saves logs to a file
        # If Beta.2 doesn't have logs yet, you'll need to run it with logging enabled
        
        # Look for log files in Beta.2 directory (recursively)
        try:
            preferred = list(self.beta2_path.rglob("ml_features.jsonl"))
            others = list(self.beta2_path.rglob("*.jsonl"))
            # Ensure preferred first and de-duplicate
            seen = set()
            log_files = []
            for p in preferred + others:
                sp = str(p)
                if p.exists() and sp not in seen:
                    log_files.append(p)
                    seen.add(sp)
        except Exception:
            # Fallback to non-recursive search
            log_files = list(self.beta2_path.glob("*.jsonl"))
        
        if not log_files:
            print("⚠️  No JSONL log files found in Beta.2 directory")
            print("   Make sure Beta.2 is saving ML-ready logs!")
            return []
        
        # Calculate cutoff timestamp (only get recent data)
        cutoff_time = time.time() - (days * 24 * 60 * 60)
        
        coins = []
        
        # Read each log file
        for log_file in log_files:
            print(f"Reading log file: {log_file}")
            
            with open(log_file, 'r') as f:
                for line in f:
                    # Skip empty lines
                    if not line.strip():
                        continue
                    
                    try:
                        # Parse JSON line
                        record = json.loads(line)
                        
                        # Check if record has timestamp
                        if 'timestamp' in record:
                            # Only include recent records
                            if record['timestamp'] >= cutoff_time:
                                coins.append(record)
                    
                    except json.JSONDecodeError as e:
                        print(f"⚠️  Skipping invalid JSON line: {e}")
                        continue
        
        print(f"✅ Extracted {len(coins)} coin records from logs")
        return coins
    
    def extract_from_memory(self) -> List[Dict[str, Any]]:
        """
        Extract data from Beta.2's in-memory storage.
        
        NOTE: This only works if Beta.2 is currently running and
        we can access its memory. For now, this is a placeholder.
        
        In production, you would either:
        1. Have Beta.2 save to a database
        2. Have Beta.2 save to log files
        3. Use a shared memory/cache system (Redis)
        
        Returns:
            List of coin records (currently empty placeholder)
        """
        print("⚠️  In-memory extraction not yet implemented")
        print("   Please use log-based extraction or implement shared storage")
        return []


class DataTransformer:
    """
    Transforms Beta.2's raw data into time-series format.
    
    KEY OPERATIONS:
    1. Normalize field names (Beta.2 might use different names)
    2. Convert timestamps to datetime objects
    3. Sort by time (oldest first) to maintain causality
    4. Derive additional features
    5. Handle missing values
    """
    
    @staticmethod
    def transform_coins(raw_coins: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        Transform list of coin records into a pandas DataFrame.
        
        Args:
            raw_coins: List of dictionaries from Beta.2
            
        Returns:
            DataFrame with standardized columns and types
        """
        if not raw_coins:
            return pd.DataFrame()
        
        # Convert to DataFrame
        df = pd.DataFrame(raw_coins)
        
        # CRITICAL: Sort by timestamp (oldest first)
        # This ensures causality is preserved!
        if 'timestamp' in df.columns:
            df = df.sort_values('timestamp').reset_index(drop=True)
        
        # Convert timestamp to datetime
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
        
        # Standardize column names (if needed)
        # Beta.2 uses these names, but we'll make sure
        column_mapping = {
            'mint': 'mint',
            'timestamp': 'timestamp',
            'score': 'beta2_score',
            'age_min': 'age_minutes',
            'liq_usd': 'liquidity_usd',
            'vol_pulse_15m': 'vol_pulse_15m',
            'buy_sell_ratio_tx': 'buy_sell_ratio',
            'fdv_to_liq': 'fdv_liq_ratio',
            'holders_delta_15m': 'holders_growth_15m',
            'top5_pct': 'top5_holder_pct',
            'pool_count': 'pool_count'
        }
        
        # Rename columns if they exist
        existing_cols = {k: v for k, v in column_mapping.items() if k in df.columns}
        df = df.rename(columns=existing_cols)
        
        # Handle missing values
        # For numerical columns, fill with 0
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        df[numeric_cols] = df[numeric_cols].fillna(0)
        
        # For categorical columns, fill with 'unknown'
        categorical_cols = df.select_dtypes(include=['object']).columns
        df[categorical_cols] = df[categorical_cols].fillna('unknown')
        
        print(f"✅ Transformed {len(df)} records")
        print(f"   Time range: {df['timestamp'].min()} to {df['timestamp'].max()}")
        
        return df
    
    @staticmethod
    def derive_additional_features(df: pd.DataFrame) -> pd.DataFrame:
        """
        Derive additional features that might be useful for ML.
        
        Args:
            df: DataFrame from transform_coins()
            
        Returns:
            DataFrame with additional features
        """
        if df.empty:
            return df
        
        # Add time-based features
        if 'timestamp' in df.columns:
            df['hour'] = df['timestamp'].dt.hour
            df['day_of_week'] = df['timestamp'].dt.dayofweek
            df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
        
        # Add regime indicator (FRESH vs YOUNG)
        if 'age_minutes' in df.columns:
            df['regime'] = df['age_minutes'].apply(
                lambda x: 'FRESH' if x <= 12 else ('YOUNG' if x <= 30 else 'OLD')
            )
        
        # Calculate vol/liq ratio if not present
        if 'vol_pulse_15m' not in df.columns and 'volume_15m' in df.columns and 'liquidity_usd' in df.columns:
            df['vol_pulse_15m'] = df['volume_15m'] / df['liquidity_usd'].replace(0, 1)
        
        return df


class DataLoader:
    """
    Loads transformed data into Beta.3.1's PostgreSQL database.
    
    TABLES:
    - coins: Master list of all coins
    - candles: OHLCV data (1min/5min/15min intervals)
    - features: Pre-computed features for each coin at each time
    - labels: Ground truth outcomes (did it pump? rug?)
    """
    
    def __init__(self):
        """Initialize database connection."""
        # Get database credentials from environment
        self.db_config = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME', 'beta31_ml'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD', '')  # REPLACE_ME in .env
        }
        
        # Test connection
        try:
            conn = self.get_connection()
            conn.close()
            print("✅ Database connection successful")
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            print("   Check your .env file and make sure PostgreSQL is running")
            raise
    
    def get_connection(self):
        """Get a new database connection."""
        return psycopg2.connect(**self.db_config)
    
    def load_coins(self, df: pd.DataFrame) -> int:
        """
        Load coin records into the 'coins' table.
        
        Args:
            df: DataFrame from DataTransformer
            
        Returns:
            Number of coins inserted
        """
        if df.empty:
            print("⚠️  No coins to load")
            return 0
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Prepare insert query
        # ON CONFLICT DO UPDATE: If coin already exists, update the record
        insert_query = """
            INSERT INTO coins (
                mint, 
                first_seen, 
                last_updated,
                beta2_score,
                liquidity_usd,
                regime,
                total_observations
            ) VALUES (
                %s, %s, %s, %s, %s, %s, 1
            )
            ON CONFLICT (mint) DO UPDATE SET
                last_updated = EXCLUDED.last_updated,
                beta2_score = EXCLUDED.beta2_score,
                liquidity_usd = EXCLUDED.liquidity_usd,
                regime = EXCLUDED.regime,
                total_observations = coins.total_observations + 1
        """
        
        # Prepare data tuples
        data = []
        for _, row in df.iterrows():
            data.append((
                row.get('mint', ''),
                row.get('timestamp', datetime.now()),
                row.get('timestamp', datetime.now()),
                float(row.get('beta2_score', 0)),
                float(row.get('liquidity_usd', 0)),
                row.get('regime', 'UNKNOWN')
            ))
        
        try:
            # Batch insert
            execute_batch(cursor, insert_query, data)
            conn.commit()
            
            inserted = len(data)
            print(f"✅ Loaded {inserted} coin records")
            
        except Exception as e:
            print(f"❌ Error loading coins: {e}")
            conn.rollback()
            inserted = 0
        
        finally:
            cursor.close()
            conn.close()
        
        return inserted
    
    def load_features(self, df: pd.DataFrame) -> int:
        """
        Load feature snapshots into the 'features' table.
        
        Each row in df becomes a feature snapshot at a specific time.
        
        Args:
            df: DataFrame with features
            
        Returns:
            Number of feature records inserted
        """
        if df.empty:
            return 0
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Insert query for features
        insert_query = """
            INSERT INTO features (
                mint,
                timestamp,
                liquidity_usd,
                volume_15m,
                vol_pulse_15m,
                buy_sell_ratio,
                fdv_liq_ratio,
                holders_growth_15m,
                top5_holder_pct,
                pool_count,
                age_minutes,
                regime,
                features_json
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (mint, timestamp) DO UPDATE SET
                liquidity_usd = EXCLUDED.liquidity_usd,
                volume_15m = EXCLUDED.volume_15m,
                features_json = EXCLUDED.features_json
        """
        
        # Prepare data
        data = []
        for _, row in df.iterrows():
            # Convert row to JSON for storage (preserves all fields)
            features_json = row.to_dict()
            
            # Remove non-serializable fields
            if 'timestamp' in features_json:
                features_json['timestamp'] = str(features_json['timestamp'])
            
            data.append((
                row.get('mint', ''),
                row.get('timestamp', datetime.now()),
                float(row.get('liquidity_usd', 0)),
                float(row.get('volume_15m', 0)),
                float(row.get('vol_pulse_15m', 0)),
                float(row.get('buy_sell_ratio', 1.0)),
                float(row.get('fdv_liq_ratio', 0)),
                float(row.get('holders_growth_15m', 0)),
                float(row.get('top5_holder_pct', 0)),
                int(row.get('pool_count', 1)),
                float(row.get('age_minutes', 0)),
                row.get('regime', 'UNKNOWN'),
                json.dumps(features_json)
            ))
        
        try:
            execute_batch(cursor, insert_query, data)
            conn.commit()
            inserted = len(data)
            print(f"✅ Loaded {inserted} feature snapshots")
        
        except Exception as e:
            print(f"❌ Error loading features: {e}")
            conn.rollback()
            inserted = 0
        
        finally:
            cursor.close()
            conn.close()
        
        return inserted


# ============================================
# MAIN ETL FUNCTION
# ============================================

def run_etl(beta2_path: str, days: int = 7) -> Tuple[int, int]:
    """
    Run the complete ETL pipeline: Extract → Transform → Load
    
    Args:
        beta2_path: Path to Beta.2 installation
        days: Number of days of data to import
        
    Returns:
        (num_coins, num_features) tuple
    """
    print("=" * 60)
    print("STARTING ETL PIPELINE")
    print("=" * 60)
    
    # Step 1: Extract
    print("\n[1/3] EXTRACTING DATA FROM BETA.2...")
    # Validate Beta.2 path; fallback to BETA2_DATA_PATH if provided path is missing
    try:
        path_obj = Path(beta2_path) if beta2_path else None
        if not path_obj or not path_obj.exists():
            env_path = os.getenv('BETA2_DATA_PATH')
            if env_path and Path(env_path).exists():
                print(f"⚠️  Provided path not found. Using BETA2_DATA_PATH instead: {env_path}")
                beta2_path = env_path
    except Exception:
        # Non-fatal; Beta2DataExtractor will validate path and raise if still bad
        pass
    extractor = Beta2DataExtractor(beta2_path)
    raw_coins = extractor.extract_from_logs(days=days)
    
    if not raw_coins:
        print("\n❌ No data extracted! Make sure Beta.2 has log files.")
        return 0, 0
    
    # Step 2: Transform
    print("\n[2/3] TRANSFORMING DATA...")
    transformer = DataTransformer()
    df = transformer.transform_coins(raw_coins)
    df = transformer.derive_additional_features(df)
    
    # Step 3: Load
    print("\n[3/3] LOADING INTO DATABASE...")
    loader = DataLoader()
    num_coins = loader.load_coins(df)
    num_features = loader.load_features(df)
    
    print("\n" + "=" * 60)
    print("ETL PIPELINE COMPLETE")
    print("=" * 60)
    print(f"✅ Coins loaded: {num_coins}")
    print(f"✅ Feature snapshots: {num_features}")
    
    return num_coins, num_features


# ============================================
# EXAMPLE USAGE (for testing)
# ============================================

if __name__ == "__main__":
    """
    Test the ETL pipeline.
    
    To run this file directly:
        python data_manager/etl.py
    """
    
    # REPLACE_ME: Update this with your Beta.2 path
    BETA2_PATH = "C:\\Users\\k\\projects\\meme-beta.2"
    
    # Run ETL for last 7 days
    num_coins, num_features = run_etl(BETA2_PATH, days=7)
    
    print(f"\n✅ ETL complete! Loaded {num_coins} coins with {num_features} features")

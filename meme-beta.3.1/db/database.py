"""
DATABASE MODULE - Helper functions for database operations

This module provides easy-to-use functions for interacting with the database.

MAIN FUNCTIONS:
- init_database(): Create all tables from schema.sql
- get_connection(): Get a database connection
- query(): Run a SELECT query
- execute(): Run INSERT/UPDATE/DELETE query
- get_coins(): Get list of coins
- get_features(): Get features for a coin/time range
- save_trade(): Record a trade
- save_run(): Record a simulation run
"""

import os
import psycopg2
from psycopg2.extras import RealDictCursor, Json
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

# For environment variables
from dotenv import load_dotenv

# Load .env file
load_dotenv()


# ============================================
# DATABASE CONNECTION
# ============================================

def get_db_config() -> Dict[str, Any]:
    """
    Get database configuration from environment variables.
    
    Returns:
        Dictionary with connection parameters
    """
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 5432)),
        'database': os.getenv('DB_NAME', 'beta31_ml'),
        'user': os.getenv('DB_USER', 'postgres'),
        'password': os.getenv('DB_PASSWORD', '')  # REPLACE_ME in .env
    }


def get_connection():
    """
    Get a new database connection.
    
    Returns:
        psycopg2 connection object
        
    Raises:
        Exception if connection fails
    """
    config = get_db_config()
    return psycopg2.connect(**config)


def test_connection() -> bool:
    """
    Test if database connection works.
    
    Returns:
        True if successful, False otherwise
    """
    try:
        conn = get_connection()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False


# ============================================
# DATABASE INITIALIZATION
# ============================================

def init_database() -> bool:
    """
    Initialize the database by running schema.sql
    
    This creates all tables, indices, and extensions.
    
    Returns:
        True if successful, False otherwise
    """
    # Find schema.sql file
    schema_path = Path(__file__).parent / 'schema.sql'
    
    if not schema_path.exists():
        print(f"❌ Schema file not found: {schema_path}")
        return False
    
    # Read schema file
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        print("Creating database schema...")
        
        # Execute schema (creates all tables)
        cursor.execute(schema_sql)
        conn.commit()
        
        print("✅ Database initialized successfully!")
        print("   Tables created:")
        
        # List all tables
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name
        """)
        
        for (table_name,) in cursor.fetchall():
            print(f"   - {table_name}")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        return False


# ============================================
# QUERY FUNCTIONS
# ============================================

def query(sql: str, params: Tuple = None, fetch_one: bool = False) -> List[Dict[str, Any]]:
    """
    Run a SELECT query and return results.
    
    Args:
        sql: SQL SELECT query
        params: Query parameters (optional)
        fetch_one: If True, return only first result
        
    Returns:
        List of dictionaries (one dict per row)
        Or single dict if fetch_one=True
    """
    conn = get_connection()
    
    # Use RealDictCursor to get results as dictionaries
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    try:
        cursor.execute(sql, params)
        
        if fetch_one:
            result = cursor.fetchone()
        else:
            result = cursor.fetchall()
        
        # Convert to regular dicts
        if result:
            if fetch_one:
                result = dict(result)
            else:
                result = [dict(row) for row in result]
        
        return result if result else (None if fetch_one else [])
        
    finally:
        cursor.close()
        conn.close()


def execute(sql: str, params: Tuple = None) -> int:
    """
    Execute an INSERT/UPDATE/DELETE query.
    
    Args:
        sql: SQL query
        params: Query parameters (optional)
        
    Returns:
        Number of rows affected
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute(sql, params)
        conn.commit()
        return cursor.rowcount
        
    except Exception as e:
        conn.rollback()
        raise e
        
    finally:
        cursor.close()
        conn.close()


# ============================================
# COIN QUERIES
# ============================================

def get_coins(
    limit: int = 100,
    regime: str = None,
    not_rugged: bool = True
) -> List[Dict[str, Any]]:
    """
    Get list of coins from database.
    
    Args:
        limit: Maximum number of coins to return
        regime: Filter by regime (FRESH, YOUNG, OLD) or None for all
        not_rugged: If True, exclude rugged coins
        
    Returns:
        List of coin records
    """
    sql = "SELECT * FROM coins WHERE 1=1"
    params = []
    
    # Add filters
    if regime:
        sql += " AND regime = %s"
        params.append(regime)
    
    if not_rugged:
        sql += " AND is_rugged = FALSE"
    
    # Order by most recent first
    sql += " ORDER BY last_updated DESC LIMIT %s"
    params.append(limit)
    
    return query(sql, tuple(params))


def get_coin_by_mint(mint: str) -> Optional[Dict[str, Any]]:
    """
    Get a specific coin by its mint address.
    
    Args:
        mint: Mint address
        
    Returns:
        Coin record or None if not found
    """
    sql = "SELECT * FROM coins WHERE mint = %s"
    return query(sql, (mint,), fetch_one=True)


# ============================================
# FEATURE QUERIES
# ============================================

def get_features(
    mint: str = None,
    start_time: datetime = None,
    end_time: datetime = None,
    limit: int = 1000
) -> List[Dict[str, Any]]:
    """
    Get feature records.
    
    Args:
        mint: Filter by specific coin (optional)
        start_time: Start of time range (optional)
        end_time: End of time range (optional)
        limit: Maximum records to return
        
    Returns:
        List of feature records
    """
    sql = "SELECT * FROM features WHERE 1=1"
    params: List[Any] = []
    
    if mint:
        sql += " AND mint = %s"
        params.append(mint)
    
    if start_time:
        sql += " AND timestamp >= %s"
        params.append(start_time)
    
    if end_time:
        sql += " AND timestamp <= %s"
        params.append(end_time)
    
    sql += " ORDER BY timestamp ASC LIMIT %s"
    params.append(limit)
    
    records = query(sql, tuple(params))
    if records:
        return records
    
    # Fallback: derive records from token_features when the features table is empty
    fallback_sql = """
        SELECT
            tf.*,
            c.mint,
            c.symbol,
            tf.created_at AS timestamp,
            tf.price_usd AS price
        FROM token_features tf
        JOIN coins c ON c.id = tf.coin_id
        WHERE 1=1
    """
    fallback_params: List[Any] = []
    
    if mint:
        fallback_sql += " AND c.mint = %s"
        fallback_params.append(mint)
    
    if start_time:
        fallback_sql += " AND tf.created_at >= %s"
        fallback_params.append(start_time)
    
    if end_time:
        fallback_sql += " AND tf.created_at <= %s"
        fallback_params.append(end_time)
    
    fallback_sql += " ORDER BY tf.created_at ASC LIMIT %s"
    fallback_params.append(limit)
    
    fallback_records = query(fallback_sql, tuple(fallback_params))
    
    for record in fallback_records:
        # Ensure timestamp/price fields exist for downstream consumers
        record.setdefault('timestamp', record.get('created_at'))
        if 'price' not in record and 'price_usd' in record:
            record['price'] = record['price_usd']
    
    return fallback_records


# ============================================
# TRADE FUNCTIONS
# ============================================

def save_trade(trade_data: Dict[str, Any]) -> int:
    """
    Save a trade to the database.
    
    Args:
        trade_data: Dictionary with trade fields
        
    Returns:
        Trade ID
    """
    sql = """
        INSERT INTO trades (
            run_id, mint, action, timestamp, price, size_usd,
            size_tokens, slippage_pct, fee_usd, pnl_usd, pnl_pct,
            confidence, model_id, top_features, reason
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        RETURNING id
    """
    
    params = (
        trade_data.get('run_id'),
        trade_data.get('mint'),
        trade_data.get('action'),
        trade_data.get('timestamp', datetime.now()),
        trade_data.get('price'),
        trade_data.get('size_usd'),
        trade_data.get('size_tokens'),
        trade_data.get('slippage_pct', 0),
        trade_data.get('fee_usd', 0),
        trade_data.get('pnl_usd'),
        trade_data.get('pnl_pct'),
        trade_data.get('confidence'),
        trade_data.get('model_id'),
        trade_data.get('top_features'),
        trade_data.get('reason')
    )
    
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    try:
        cursor.execute(sql, params)
        result = cursor.fetchone()
        conn.commit()
        return result['id'] if result else None
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def get_trades(run_id: str) -> List[Dict[str, Any]]:
    """
    Get all trades for a specific run.
    
    Args:
        run_id: Run identifier
        
    Returns:
        List of trade records
    """
    sql = "SELECT * FROM trades WHERE run_id = %s ORDER BY timestamp ASC"
    return query(sql, (run_id,))


# ============================================
# RUN FUNCTIONS
# ============================================

def save_run(run_data: Dict[str, Any]) -> int:
    """
    Save a simulation/training run to the database.
    
    Args:
        run_data: Dictionary with run fields
        
    Returns:
        Run ID
    """
    sql = """
        INSERT INTO runs (
            run_id, run_type, model_id, start_time, end_time,
            initial_bankroll, final_bankroll, net_pnl, net_pnl_pct,
            total_trades, num_wins, num_losses, win_rate,
            max_drawdown, sharpe_ratio, config_json, status
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        RETURNING id
    """
    
    params = (
        run_data.get('run_id'),
        run_data.get('run_type'),
        run_data.get('model_id'),
        run_data.get('start_time', datetime.now()),
        run_data.get('end_time'),
        run_data.get('initial_bankroll'),
        run_data.get('final_bankroll'),
        run_data.get('net_pnl'),
        run_data.get('net_pnl_pct'),
        run_data.get('total_trades', 0),
        run_data.get('num_wins', 0),
        run_data.get('num_losses', 0),
        run_data.get('win_rate'),
        run_data.get('max_drawdown'),
        run_data.get('sharpe_ratio'),
        run_data.get('config_json'),
        run_data.get('status', 'RUNNING')
    )
    
    result = query(sql, params, fetch_one=True)
    return result['id'] if result else None


def update_run(run_id: str, updates: Dict[str, Any]) -> bool:
    """
    Update a run with new metrics.
    
    Args:
        run_id: Run identifier
        updates: Dictionary of fields to update
        
    Returns:
        True if successful
    """
    # Build UPDATE query dynamically
    set_clauses = []
    params = []
    
    for key, value in updates.items():
        set_clauses.append(f"{key} = %s")
        params.append(value)
    
    # Add updated_at
    set_clauses.append("updated_at = NOW()")
    
    # Add run_id to params
    params.append(run_id)
    
    sql = f"UPDATE runs SET {', '.join(set_clauses)} WHERE run_id = %s"
    
    try:
        execute(sql, tuple(params))
        return True
    except:
        return False


def get_run(run_id: str) -> Optional[Dict[str, Any]]:
    """
    Get a specific run by ID.
    
    Args:
        run_id: Run identifier
        
    Returns:
        Run record or None
    """
    sql = "SELECT * FROM runs WHERE run_id = %s"
    return query(sql, (run_id,), fetch_one=True)


# ============================================
# MODEL FUNCTIONS
# ============================================

def save_model(model_data: Dict[str, Any]) -> int:
    """
    Save a model to the registry.
    
    Args:
        model_data: Dictionary with model fields
        
    Returns:
        Model database ID
    """
    sql = """
        INSERT INTO models (
            model_id, model_type, version, training_data_days,
            training_samples, test_samples, test_accuracy,
            model_path, feature_importance, status
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        RETURNING id
    """
    
    feature_importance = model_data.get('feature_importance')

    def _coerce_value(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return value

    if isinstance(feature_importance, dict):
        feature_importance = {k: _coerce_value(v) for k, v in feature_importance.items()}
        feature_importance = Json(feature_importance)
    elif isinstance(feature_importance, list):
        feature_importance = Json([_coerce_value(v) for v in feature_importance])

    params = (
        model_data.get('model_id'),
        model_data.get('model_type'),
        model_data.get('version', '1.0.0'),
        model_data.get('training_data_days'),
        model_data.get('training_samples'),
        model_data.get('test_samples'),
        model_data.get('test_accuracy'),
        model_data.get('model_path'),
        feature_importance,
        model_data.get('status', 'ACTIVE')
    )
    
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    try:
        cursor.execute(sql, params)
        result = cursor.fetchone()
        conn.commit()
        return result['id'] if result else None
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def get_model(model_id: str) -> Optional[Dict[str, Any]]:
    """
    Get a model from the registry.
    
    Args:
        model_id: Model identifier
        
    Returns:
        Model record or None
    """
    sql = "SELECT * FROM models WHERE model_id = %s"
    return query(sql, (model_id,), fetch_one=True)


def get_all_models(model_type: str = None) -> List[Dict[str, Any]]:
    """
    Get all models, optionally filtered by type.
    
    Args:
        model_type: Filter by model type (optional)
        
    Returns:
        List of model records
    """
    if model_type:
        sql = "SELECT * FROM models WHERE model_type = %s ORDER BY trained_on DESC"
        return query(sql, (model_type,))
    else:
        sql = "SELECT * FROM models ORDER BY trained_on DESC"
        return query(sql)


# ============================================
# EXAMPLE USAGE
# ============================================

if __name__ == "__main__":
    """
    Test database functions.
    
    To run: python db/database.py
    """
    
    print("Testing database connection...")
    
    if test_connection():
        print("✅ Connection successful!")
        
        # Test getting coins
        print("\nFetching coins...")
        coins = get_coins(limit=5)
        print(f"Found {len(coins)} coins")
        
        if coins:
            print(f"\nExample coin: {coins[0]['mint']}")
    else:
        print("❌ Connection failed!")
        print("Make sure:")
        print("1. PostgreSQL is running")
        print("2. .env file has correct credentials")
        print("3. Database exists (or run init_database())")

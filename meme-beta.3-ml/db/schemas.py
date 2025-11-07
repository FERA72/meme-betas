# db/schemas.py
"""
Database schemas for Beta.3 ML Trading System

Tables:
- candles: OHLCV + microstructure data per mint
- trades: All trades (backtest + live)
- runs: Trading runs (sessions)
- strategies: Strategy definitions
- models: ML model registry
- evals: Strategy evaluation results
- features: Computed features cache

NOTE: This uses PostgreSQL. You'll need to:
1. Install PostgreSQL
2. Create a database (e.g., "beta3_ml")
3. Update the connection string below with your credentials
"""

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# ============================================================================
# DATABASE CONNECTION - REPLACE WITH YOUR CREDENTIALS
# ============================================================================

# REPLACE_ME: Update these with your PostgreSQL credentials
DB_CONFIG = {
    'host': 'localhost',  # REPLACE_ME if not localhost
    'port': 5432,         # REPLACE_ME if different port
    'database': 'beta3_ml',  # REPLACE_ME with your database name
    'user': 'postgres',   # REPLACE_ME with your username
    'password': '!Morris2004'  # REPLACE_ME with your password
}


def get_connection():
    """
    Get a connection to the database.

    Returns:
        psycopg2 connection object

    Raises:
        Exception if connection fails
    """
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"Failed to connect to database: {e}")
        raise


def create_database(db_name: str = 'beta3_ml'):
    """
    Create the database if it doesn't exist.

    This connects to the default 'postgres' database to create the target database.

    Args:
        db_name: Name of database to create
    """
    try:
        # Connect to default postgres database
        conn = psycopg2.connect(
            host=DB_CONFIG['host'],
            port=DB_CONFIG['port'],
            database='postgres',
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password']
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()

        # Check if database exists
        cursor.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (db_name,)
        )
        exists = cursor.fetchone()

        if not exists:
            # Create database
            cursor.execute(sql.SQL("CREATE DATABASE {}").format(
                sql.Identifier(db_name)
            ))
            logger.info(f"Created database: {db_name}")
        else:
            logger.info(f"Database {db_name} already exists")

        cursor.close()
        conn.close()

    except Exception as e:
        logger.error(f"Error creating database: {e}")
        raise


# ============================================================================
# TABLE CREATION SQL
# ============================================================================

# Table: candles
# Stores OHLCV data + microstructure features for each mint
CREATE_CANDLES_TABLE = """
CREATE TABLE IF NOT EXISTS candles (
    id BIGSERIAL PRIMARY KEY,
    mint VARCHAR(44) NOT NULL,           -- Solana mint address
    timestamp TIMESTAMP NOT NULL,        -- Candle timestamp
    
    -- OHLCV
    open DECIMAL(20, 8) NOT NULL,
    high DECIMAL(20, 8) NOT NULL,
    low DECIMAL(20, 8) NOT NULL,
    close DECIMAL(20, 8) NOT NULL,
    volume DECIMAL(20, 2) NOT NULL,
    
    -- Volume breakdown
    buy_volume DECIMAL(20, 2),           -- Buy volume
    sell_volume DECIMAL(20, 2),          -- Sell volume
    trades_count INTEGER,                -- Number of trades
    
    -- Liquidity metrics
    liquidity_usd DECIMAL(20, 2),        -- Pool liquidity in USD
    fdv DECIMAL(20, 2),                  -- Fully diluted valuation
    market_cap DECIMAL(20, 2),           -- Market cap
    
    -- Whale activity
    whale_inflow DECIMAL(20, 2),         -- Net whale inflow (buys - sells)
    whale_count INTEGER,                 -- Number of whale transactions
    top5_holder_pct DECIMAL(5, 2),       -- % held by top 5 holders
    
    -- Microstructure
    bid_ask_spread DECIMAL(10, 6),       -- Bid-ask spread %
    price_impact_1k DECIMAL(10, 6),      -- Price impact for $1k trade
    
    -- Metadata
    source VARCHAR(50),                  -- Data source (e.g., 'dexscreener')
    created_at TIMESTAMP DEFAULT NOW(),
    
    -- Constraints
    UNIQUE(mint, timestamp)              -- One candle per mint per timestamp
);

-- Indices for fast time-range queries per mint
CREATE INDEX IF NOT EXISTS idx_candles_mint_time ON candles(mint, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_candles_timestamp ON candles(timestamp DESC);
"""

# Table: trades
# Stores all trade executions (backtest + live simulation + real)
CREATE_TRADES_TABLE = """
CREATE TABLE IF NOT EXISTS trades (
    id BIGSERIAL PRIMARY KEY,
    run_id VARCHAR(100) NOT NULL,        -- Links to runs table
    mint VARCHAR(44) NOT NULL,           -- Which coin was traded
    timestamp TIMESTAMP NOT NULL,        -- When trade executed
    
    -- Trade details
    side VARCHAR(10) NOT NULL,           -- 'buy' or 'sell'
    quantity DECIMAL(20, 8) NOT NULL,    -- Amount of tokens
    price DECIMAL(20, 8) NOT NULL,       -- Execution price
    value_usd DECIMAL(20, 2) NOT NULL,   -- Dollar value
    
    -- Costs
    fees DECIMAL(20, 2) DEFAULT 0,       -- Trading fees
    slippage_pct DECIMAL(10, 6),         -- Actual slippage %
    price_impact_pct DECIMAL(10, 6),     -- Price impact %
    
    -- PnL (for exits)
    pnl_usd DECIMAL(20, 2),              -- Profit/loss in USD
    pnl_pct DECIMAL(10, 4),              -- Profit/loss %
    
    -- Context
    reason_json JSONB,                   -- Why this trade (signal details, features)
    strategy_id VARCHAR(100),            -- Which strategy made this decision
    model_id VARCHAR(100),               -- Which model version (if ML)
    confidence DECIMAL(5, 4),            -- Confidence score (0-1)
    
    -- Position info
    position_id VARCHAR(100),            -- Groups entry/exit of same position
    entry_price DECIMAL(20, 8),          -- Entry price (for exits)
    hold_time_minutes INTEGER,           -- How long position was held
    
    -- Metadata
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indices for querying trades
CREATE INDEX IF NOT EXISTS idx_trades_run_id ON trades(run_id);
CREATE INDEX IF NOT EXISTS idx_trades_mint ON trades(mint);
CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_trades_strategy ON trades(strategy_id);
CREATE INDEX IF NOT EXISTS idx_trades_position ON trades(position_id);
"""

# Table: runs
# Trading run sessions (backtest or live simulation)
CREATE_RUNS_TABLE = """
CREATE TABLE IF NOT EXISTS runs (
    id VARCHAR(100) PRIMARY KEY,         -- Unique run ID (e.g., 'backtest_20250101_momentum_v1')
    mint VARCHAR(44),                    -- Mint being traded (NULL for multi-mint runs)
    mode VARCHAR(20) NOT NULL,           -- 'backtest', 'live_sim', 'paper', 'real'
    
    -- Time window
    started_at TIMESTAMP NOT NULL,
    ended_at TIMESTAMP,
    
    -- Bankroll
    bankroll_start DECIMAL(20, 2) NOT NULL,
    bankroll_end DECIMAL(20, 2),
    
    -- Performance metrics (computed at end)
    total_pnl DECIMAL(20, 2),
    total_pnl_pct DECIMAL(10, 4),
    num_trades INTEGER DEFAULT 0,
    num_wins INTEGER DEFAULT 0,
    num_losses INTEGER DEFAULT 0,
    win_rate DECIMAL(5, 4),
    max_drawdown_pct DECIMAL(10, 4),
    sharpe_ratio DECIMAL(10, 4),
    profit_factor DECIMAL(10, 4),
    
    -- Strategy used
    strategy_id VARCHAR(100),
    model_id VARCHAR(100),
    
    -- Status
    status VARCHAR(20) DEFAULT 'running',  -- 'running', 'completed', 'stopped', 'error'
    error_message TEXT,
    
    -- Config
    config_json JSONB,                   -- Full config snapshot
    
    -- Notes
    notes TEXT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_runs_strategy ON runs(strategy_id);
CREATE INDEX IF NOT EXISTS idx_runs_mint ON runs(mint);
CREATE INDEX IF NOT EXISTS idx_runs_mode ON runs(mode);
CREATE INDEX IF NOT EXISTS idx_runs_started_at ON runs(started_at DESC);
"""

# Table: strategies
# Strategy definitions (YAML specs)
CREATE_STRATEGIES_TABLE = """
CREATE TABLE IF NOT EXISTS strategies (
    id VARCHAR(100) PRIMARY KEY,         -- Strategy ID (from meta.name)
    version VARCHAR(20) NOT NULL,        -- Version (from meta.version)
    yaml_content TEXT NOT NULL,          -- Full YAML content
    yaml_hash VARCHAR(64) NOT NULL,      -- SHA256 hash of YAML (detect changes)
    
    -- Metadata
    author VARCHAR(100),
    description TEXT,
    tags TEXT[],                         -- Array of tags
    
    -- Compiled policy (serialized)
    compiled_policy BYTEA,               -- Pickled Policy object (optional)
    
    -- Ownership
    owner VARCHAR(100),                  -- Who created this strategy
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(id, version)
);

CREATE INDEX IF NOT EXISTS idx_strategies_tags ON strategies USING GIN(tags);
"""

# Table: models
# ML model registry (for learner)
CREATE_MODELS_TABLE = """
CREATE TABLE IF NOT EXISTS models (
    id VARCHAR(100) PRIMARY KEY,         -- Model ID (e.g., 'xgb_momentum_20250101')
    kind VARCHAR(50) NOT NULL,           -- 'imitation', 'cql', 'bandit', 'ensemble'
    
    -- Model file location
    model_path TEXT NOT NULL,            -- Path to saved model file (.pkl, .joblib, etc.)
    
    -- Training info
    strategy_id VARCHAR(100),            -- Base strategy this was trained on
    parent_model_id VARCHAR(100),        -- Parent model (for iterative training)
    training_runs TEXT[],                -- Array of run IDs used for training
    
    -- Metrics
    metrics_json JSONB,                  -- Training/validation metrics
    
    -- Versioning
    version INTEGER DEFAULT 1,
    
    -- Status
    status VARCHAR(20) DEFAULT 'active',  -- 'active', 'deprecated', 'testing'
    
    created_at TIMESTAMP DEFAULT NOW(),
    
    FOREIGN KEY (parent_model_id) REFERENCES models(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_models_strategy ON models(strategy_id);
CREATE INDEX IF NOT EXISTS idx_models_kind ON models(kind);
"""

# Table: evals
# Strategy evaluation results (backtest summaries)
CREATE_EVALS_TABLE = """
CREATE TABLE IF NOT EXISTS evals (
    id VARCHAR(100) PRIMARY KEY,         -- Eval ID
    strategy_id VARCHAR(100) NOT NULL,
    run_id VARCHAR(100),                 -- Associated run (if any)
    
    -- Evaluation window
    mint VARCHAR(44),                    -- Specific mint (or NULL for multi-mint)
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    
    -- Metrics
    metrics_json JSONB NOT NULL,         -- All evaluation metrics
    
    -- Pass/fail thresholds
    pass_bool BOOLEAN,                   -- Did strategy pass thresholds?
    fail_reasons TEXT[],                 -- Why it failed (if any)
    
    -- Regime analysis
    regime_performance JSONB,            -- Performance broken down by market regime
    
    created_at TIMESTAMP DEFAULT NOW(),
    
    FOREIGN KEY (strategy_id) REFERENCES strategies(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_evals_strategy ON evals(strategy_id);
CREATE INDEX IF NOT EXISTS idx_evals_mint ON evals(mint);
CREATE INDEX IF NOT EXISTS idx_evals_pass ON evals(pass_bool);
"""

# Table: features
# Feature cache (computed features for candles)
CREATE_FEATURES_TABLE = """
CREATE TABLE IF NOT EXISTS features (
    id BIGSERIAL PRIMARY KEY,
    candle_id BIGINT NOT NULL,           -- References candles.id
    
    -- Feature values (JSONB for flexibility)
    features_json JSONB NOT NULL,        -- {'rsi_14': 45.2, 'bb_position': 0.35, ...}
    
    -- Metadata
    feature_version VARCHAR(20),         -- Feature computation version
    computed_at TIMESTAMP DEFAULT NOW(),
    
    FOREIGN KEY (candle_id) REFERENCES candles(id) ON DELETE CASCADE,
    UNIQUE(candle_id)                    -- One feature row per candle
);

CREATE INDEX IF NOT EXISTS idx_features_candle ON features(candle_id);
"""


# ============================================================================
# INITIALIZATION FUNCTION
# ============================================================================

def init_database():
    """
    Initialize database with all tables and indices.

    This is idempotent - safe to run multiple times.

    Steps:
    1. Create database if doesn't exist
    2. Create all tables
    3. Create all indices
    """
    logger.info("Initializing database...")

    # Step 1: Create database
    try:
        create_database(DB_CONFIG['database'])
    except Exception as e:
        logger.warning(f"Could not create database: {e}")

    # Step 2: Create tables
    conn = get_connection()
    cursor = conn.cursor()

    tables = [
        ('candles', CREATE_CANDLES_TABLE),
        ('trades', CREATE_TRADES_TABLE),
        ('runs', CREATE_RUNS_TABLE),
        ('strategies', CREATE_STRATEGIES_TABLE),
        ('models', CREATE_MODELS_TABLE),
        ('evals', CREATE_EVALS_TABLE),
        ('features', CREATE_FEATURES_TABLE),
    ]

    for table_name, create_sql in tables:
        try:
            cursor.execute(create_sql)
            conn.commit()
            logger.info(f"✓ Table {table_name} ready")
        except Exception as e:
            logger.error(f"✗ Failed to create table {table_name}: {e}")
            conn.rollback()

    cursor.close()
    conn.close()

    logger.info("Database initialization complete!")


def drop_all_tables():
    """
    Drop all tables (for clean slate in development).

    WARNING: This deletes ALL data!
    """
    logger.warning("Dropping all tables...")

    conn = get_connection()
    cursor = conn.cursor()

    tables = ['features', 'evals', 'models',
              'strategies', 'trades', 'runs', 'candles']

    for table in tables:
        try:
            cursor.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
            logger.info(f"✓ Dropped table {table}")
        except Exception as e:
            logger.error(f"✗ Failed to drop table {table}: {e}")

    conn.commit()
    cursor.close()
    conn.close()

    logger.info("All tables dropped!")


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def save_candle(mint: str, timestamp: datetime, ohlcv: dict, extra: dict = None):
    """
    Save a candle to the database.

    Args:
        mint: Mint address
        timestamp: Candle timestamp
        ohlcv: Dict with keys: open, high, low, close, volume
        extra: Optional dict with additional fields (buy_volume, liquidity_usd, etc.)
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Build insert with provided fields
    fields = ['mint', 'timestamp', 'open', 'high', 'low', 'close', 'volume']
    values = [mint, timestamp, ohlcv['open'], ohlcv['high'],
              ohlcv['low'], ohlcv['close'], ohlcv['volume']]

    if extra:
        fields.extend(extra.keys())
        values.extend(extra.values())

    placeholders = ','.join(['%s'] * len(values))

    sql_query = f"""
        INSERT INTO candles ({','.join(fields)})
        VALUES ({placeholders})
        ON CONFLICT (mint, timestamp) DO UPDATE
        SET {','.join([f'{f}=EXCLUDED.{f}' for f in fields[2:]])}
    """

    cursor.execute(sql_query, values)
    conn.commit()
    cursor.close()
    conn.close()


def get_candles(mint: str, start_time: datetime, end_time: datetime):
    """
    Fetch candles for a mint in a time range.

    Args:
        mint: Mint address
        start_time: Start timestamp
        end_time: End timestamp

    Returns:
        List of dicts (one per candle)
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM candles
        WHERE mint = %s AND timestamp >= %s AND timestamp <= %s
        ORDER BY timestamp ASC
    """, (mint, start_time, end_time))

    columns = [desc[0] for desc in cursor.description]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]

    cursor.close()
    conn.close()

    return results


if __name__ == '__main__':
    # When run directly, initialize the database
    logging.basicConfig(level=logging.INFO)

    print("\n" + "="*60)
    print("Beta.3 ML Database Setup")
    print("="*60 + "\n")

    print("This will create the PostgreSQL database and tables.")
    print(
        f"Database: {DB_CONFIG['database']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    print("\nMake sure you've:")
    print("1. Installed PostgreSQL")
    print("2. Updated DB_CONFIG with your credentials")
    print("")

    response = input("Proceed? (yes/no): ").strip().lower()

    if response == 'yes':
        init_database()
        print("\n✓ Database initialized successfully!")
    else:
        print("Aborted.")

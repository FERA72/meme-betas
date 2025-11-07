-- ============================================
-- BETA.3.1 ML AGENT DATABASE SCHEMA
-- PostgreSQL 12+
-- ============================================

-- Enable UUID extension for generating unique IDs
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================
-- TABLE: coins
-- Master list of all discovered coins
-- ============================================
CREATE TABLE IF NOT EXISTS coins (
    id SERIAL PRIMARY KEY,
    mint VARCHAR(100) UNIQUE NOT NULL,            -- Solana mint address (unique identifier)
    symbol VARCHAR(50),                           -- Token symbol
    pair_address VARCHAR(100),                    -- Pair address on DEX
    deployer VARCHAR(100),                        -- Deployer wallet address
    first_seen TIMESTAMP,                         -- When first discovered
    discovered_at TIMESTAMP NOT NULL DEFAULT NOW(), -- Discovery timestamp
    last_updated TIMESTAMP,                       -- Last time we got data
    beta2_score FLOAT DEFAULT 0,                  -- Latest Beta.2 score
    liquidity_usd FLOAT DEFAULT 0,                -- Latest liquidity in USD
    regime VARCHAR(20),                           -- FRESH, YOUNG, or OLD
    total_observations INTEGER DEFAULT 0,         -- How many times we've seen this coin
    is_rugged BOOLEAN DEFAULT FALSE,              -- True if detected as rug
    rug_timestamp TIMESTAMP,                      -- When rug was detected
    is_revived BOOLEAN DEFAULT FALSE,             -- True if revived after rug
    notes TEXT,                                   -- Any special notes about this coin
    created_at TIMESTAMP DEFAULT NOW()
);

-- Index for fast lookups by mint
CREATE INDEX IF NOT EXISTS idx_coins_mint ON coins(mint);

-- Index for time-based queries
CREATE INDEX IF NOT EXISTS idx_coins_first_seen ON coins(first_seen);


-- ============================================
-- TABLE: token_features
-- Real-time features from scanner
-- ============================================
CREATE TABLE IF NOT EXISTS token_features (
    id SERIAL PRIMARY KEY,
    coin_id INTEGER REFERENCES coins(id),
    
    -- Core metrics
    liq_usd FLOAT DEFAULT 0,
    fdv FLOAT DEFAULT 0,
    market_cap FLOAT DEFAULT 0,
    fdv_to_liq FLOAT DEFAULT 0,
    price_usd FLOAT DEFAULT 0,
    age_min FLOAT DEFAULT 0,
    
    -- Volume metrics
    vol_5m_usd FLOAT DEFAULT 0,
    vol_15m_usd FLOAT DEFAULT 0,
    vol_1h_usd FLOAT DEFAULT 0,
    vol_24h_usd FLOAT DEFAULT 0,
    vol_pulse_15m FLOAT DEFAULT 0,
    vol_to_liq_24h FLOAT DEFAULT 0,
    
    -- Transaction data
    buys_5m INTEGER DEFAULT 0,
    sells_5m INTEGER DEFAULT 0,
    buys_1h INTEGER DEFAULT 0,
    sells_1h INTEGER DEFAULT 0,
    buys_24h INTEGER DEFAULT 0,
    sells_24h INTEGER DEFAULT 0,
    buy_sell_ratio_tx FLOAT DEFAULT 0,
    
    -- Price changes
    price_change_5m FLOAT DEFAULT 0,
    price_change_1h FLOAT DEFAULT 0,
    price_change_24h FLOAT DEFAULT 0,
    
    -- Holder metrics
    holders INTEGER DEFAULT 0,
    holders_delta_15m INTEGER DEFAULT 0,
    holders_delta_60m INTEGER DEFAULT 0,
    top5_pct FLOAT DEFAULT 0,
    
    -- Pool info
    pool_count INTEGER DEFAULT 1,
    
    -- Scoring
    score FLOAT DEFAULT 0,
    regime VARCHAR(20),
    is_winner BOOLEAN DEFAULT FALSE,
    risk_score VARCHAR(20),
    
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indices
CREATE INDEX IF NOT EXISTS idx_token_features_coin_id ON token_features(coin_id);
CREATE INDEX IF NOT EXISTS idx_token_features_created_at ON token_features(created_at);
CREATE INDEX IF NOT EXISTS idx_token_features_score ON token_features(score);


-- ============================================
-- TABLE: candles
-- OHLCV (Open, High, Low, Close, Volume) data
-- This is time-series price data at different intervals
-- ============================================
CREATE TABLE IF NOT EXISTS candles (
    id SERIAL PRIMARY KEY,
    mint VARCHAR(100) NOT NULL,                    -- Which coin this candle is for
    timestamp TIMESTAMP NOT NULL,                  -- Start time of candle
    interval VARCHAR(10) NOT NULL,                 -- 1m, 5m, 15m, 1h, etc.
    open_price FLOAT,                              -- Opening price
    high_price FLOAT,                              -- Highest price in interval
    low_price FLOAT,                               -- Lowest price in interval
    close_price FLOAT,                             -- Closing price
    volume FLOAT,                                  -- Total volume in interval
    volume_usd FLOAT,                              -- Volume in USD
    num_trades INTEGER,                            -- Number of trades
    num_buys INTEGER,                              -- Number of buy trades
    num_sells INTEGER,                             -- Number of sell trades
    created_at TIMESTAMP DEFAULT NOW(),
    
    -- Ensure we don't have duplicate candles
    UNIQUE(mint, timestamp, interval)
);

-- Indices for fast time-range queries
CREATE INDEX IF NOT EXISTS idx_candles_mint ON candles(mint);
CREATE INDEX IF NOT EXISTS idx_candles_timestamp ON candles(timestamp);
CREATE INDEX IF NOT EXISTS idx_candles_mint_time ON candles(mint, timestamp);


-- ============================================
-- TABLE: features
-- Pre-computed features for each coin at each time
-- This is the core data that ML models will train on
-- ============================================
CREATE TABLE IF NOT EXISTS features (
    id SERIAL PRIMARY KEY,
    mint VARCHAR(100) NOT NULL,                    -- Which coin
    timestamp TIMESTAMP NOT NULL,                  -- When features were computed
    
    -- Core features (derived from Beta.2)
    liquidity_usd FLOAT DEFAULT 0,
    volume_15m FLOAT DEFAULT 0,
    vol_pulse_15m FLOAT DEFAULT 0,                 -- volume / liquidity
    buy_sell_ratio FLOAT DEFAULT 1.0,
    fdv_liq_ratio FLOAT DEFAULT 0,                 -- FDV / Liquidity
    holders_growth_15m FLOAT DEFAULT 0,
    top5_holder_pct FLOAT DEFAULT 0,
    pool_count INTEGER DEFAULT 1,
    age_minutes FLOAT DEFAULT 0,
    regime VARCHAR(20),
    
    -- Technical indicators (will be computed by feature_engineer)
    price_return_5m FLOAT,                         -- % return in last 5 min
    price_return_15m FLOAT,                        -- % return in last 15 min
    volatility_5m FLOAT,                           -- Price volatility
    momentum_score FLOAT,                          -- Momentum indicator
    rsi_14 FLOAT,                                  -- Relative Strength Index
    macd FLOAT,                                    -- MACD indicator
    
    -- Risk metrics
    liquidity_stability FLOAT,                     -- How stable is LP?
    deployer_risk_score FLOAT,                     -- Risk from deployer activity
    holder_concentration_risk FLOAT,               -- Risk from whale concentration
    
    -- Full feature set stored as JSON (for flexibility)
    features_json JSONB,
    
    -- Ensure no duplicates
    UNIQUE(mint, timestamp)
);

-- Indices for queries
CREATE INDEX IF NOT EXISTS idx_features_mint ON features(mint);
CREATE INDEX IF NOT EXISTS idx_features_timestamp ON features(timestamp);
CREATE INDEX IF NOT EXISTS idx_features_mint_time ON features(mint, timestamp);

-- Index for JSONB queries (if needed)
CREATE INDEX IF NOT EXISTS idx_features_json ON features USING GIN (features_json);


-- ============================================
-- TABLE: labels
-- Ground truth outcomes for training
-- "Did this coin pump? Did it rug?"
-- ============================================
CREATE TABLE IF NOT EXISTS labels (
    id SERIAL PRIMARY KEY,
    mint VARCHAR(100) NOT NULL,
    timestamp TIMESTAMP NOT NULL,                  -- Decision time
    
    -- Future outcomes (looking ahead from timestamp)
    return_5m FLOAT,                               -- Return 5 min later
    return_15m FLOAT,                              -- Return 15 min later
    return_30m FLOAT,                              -- Return 30 min later
    return_1h FLOAT,                               -- Return 1 hour later
    return_4h FLOAT,                               -- Return 4 hours later
    
    -- Max return achieved (within 4h)
    max_return FLOAT,
    max_return_time INTEGER,                       -- Minutes to max return
    
    -- Drawdown (if position went negative)
    max_drawdown FLOAT,
    max_drawdown_time INTEGER,
    
    -- Binary labels
    is_profitable_5m BOOLEAN,                      -- Profitable after 5m?
    is_profitable_15m BOOLEAN,
    is_profitable_30m BOOLEAN,
    is_profitable_1h BOOLEAN,
    is_pump BOOLEAN,                               -- Did it pump (>20%)?
    is_rug BOOLEAN,                                -- Did it rug?
    
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(mint, timestamp)
);

-- Indices
CREATE INDEX IF NOT EXISTS idx_labels_mint ON labels(mint);
CREATE INDEX IF NOT EXISTS idx_labels_timestamp ON labels(timestamp);


-- ============================================
-- TABLE: trades
-- Record of all simulated/live trades
-- ============================================
CREATE TABLE IF NOT EXISTS trades (
    id SERIAL PRIMARY KEY,
    run_id VARCHAR(100) NOT NULL,                  -- Which simulation run
    mint VARCHAR(100) NOT NULL,
    
    -- Trade info
    action VARCHAR(10) NOT NULL,                   -- BUY or SELL
    timestamp TIMESTAMP NOT NULL,
    price FLOAT NOT NULL,
    size_usd FLOAT NOT NULL,                       -- Size in USD
    size_tokens FLOAT,                             -- Number of tokens
    
    -- Slippage and fees
    slippage_pct FLOAT DEFAULT 0,
    fee_usd FLOAT DEFAULT 0,
    
    -- PnL (for sell trades)
    pnl_usd FLOAT,
    pnl_pct FLOAT,
    
    -- Decision context
    confidence FLOAT,                              -- Model confidence (0-1)
    model_id VARCHAR(100),                         -- Which model made decision
    top_features JSONB,                            -- Top contributing features
    reason TEXT,                                   -- Why this trade?
    
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indices
CREATE INDEX IF NOT EXISTS idx_trades_run_id ON trades(run_id);
CREATE INDEX IF NOT EXISTS idx_trades_mint ON trades(mint);
CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp);


-- ============================================
-- TABLE: runs
-- Simulation/training runs metadata
-- ============================================
CREATE TABLE IF NOT EXISTS runs (
    id SERIAL PRIMARY KEY,
    run_id VARCHAR(100) UNIQUE NOT NULL,           -- Unique identifier
    run_type VARCHAR(50) NOT NULL,                 -- BACKTEST, LIVE_SIM, TRAINING
    model_id VARCHAR(100),                         -- Which model (if applicable)
    
    -- Time range
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    duration_seconds INTEGER,
    
    -- Performance metrics
    initial_bankroll FLOAT,
    final_bankroll FLOAT,
    net_pnl FLOAT,
    net_pnl_pct FLOAT,
    
    -- Trade statistics
    total_trades INTEGER DEFAULT 0,
    num_wins INTEGER DEFAULT 0,
    num_losses INTEGER DEFAULT 0,
    win_rate FLOAT,
    
    -- Risk metrics
    max_drawdown FLOAT,
    sharpe_ratio FLOAT,
    sortino_ratio FLOAT,
    
    -- Configuration
    config_json JSONB,                             -- Run configuration
    
    -- Status
    status VARCHAR(20) DEFAULT 'RUNNING',          -- RUNNING, COMPLETED, FAILED
    error_message TEXT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indices
CREATE INDEX IF NOT EXISTS idx_runs_run_id ON runs(run_id);
CREATE INDEX IF NOT EXISTS idx_runs_model_id ON runs(model_id);
CREATE INDEX IF NOT EXISTS idx_runs_start_time ON runs(start_time);


-- ============================================
-- TABLE: models
-- ML model registry
-- Tracks all trained models and their versions
-- ============================================
CREATE TABLE IF NOT EXISTS models (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(100) UNIQUE NOT NULL,         -- Unique model identifier
    model_type VARCHAR(50) NOT NULL,               -- imitation, offline_rl, ensemble
    version VARCHAR(20),                           -- Version number
    
    -- Training info
    trained_on TIMESTAMP DEFAULT NOW(),
    training_data_days INTEGER,
    training_samples INTEGER,
    test_samples INTEGER,
    
    -- Performance metrics (on test set)
    test_accuracy FLOAT,
    test_precision FLOAT,
    test_recall FLOAT,
    test_f1_score FLOAT,
    test_auc FLOAT,
    
    -- Backtest performance
    backtest_sharpe FLOAT,
    backtest_win_rate FLOAT,
    backtest_pnl_pct FLOAT,
    
    -- Model file paths
    model_path TEXT,                               -- Where model file is saved
    config_path TEXT,                              -- Model configuration
    
    -- Feature importance (stored as JSON)
    feature_importance JSONB,
    
    -- Status
    status VARCHAR(20) DEFAULT 'ACTIVE',           -- ACTIVE, ARCHIVED, DEPRECATED
    notes TEXT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indices
CREATE INDEX IF NOT EXISTS idx_models_model_id ON models(model_id);
CREATE INDEX IF NOT EXISTS idx_models_model_type ON models(model_type);


-- ============================================
-- TABLE: evaluations
-- Model evaluation results
-- ============================================
CREATE TABLE IF NOT EXISTS evaluations (
    id SERIAL PRIMARY KEY,
    eval_id VARCHAR(100) UNIQUE NOT NULL,
    model_id VARCHAR(100) NOT NULL,
    
    -- Evaluation period
    eval_start TIMESTAMP NOT NULL,
    eval_end TIMESTAMP NOT NULL,
    
    -- Performance metrics
    net_pnl FLOAT,
    net_pnl_pct FLOAT,
    sharpe_ratio FLOAT,
    sortino_ratio FLOAT,
    max_drawdown FLOAT,
    win_rate FLOAT,
    profit_factor FLOAT,
    
    -- Trade stats
    total_trades INTEGER,
    avg_win FLOAT,
    avg_loss FLOAT,
    largest_win FLOAT,
    largest_loss FLOAT,
    
    -- Full results (JSON)
    results_json JSONB,
    
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indices
CREATE INDEX IF NOT EXISTS idx_evaluations_model_id ON evaluations(model_id);
CREATE INDEX IF NOT EXISTS idx_evaluations_eval_start ON evaluations(eval_start);


-- ============================================
-- TABLE: simulation_outcomes
-- Live simulation results for ML learning
-- ============================================
CREATE TABLE IF NOT EXISTS simulation_outcomes (
    id SERIAL PRIMARY KEY,
    coin_id INTEGER REFERENCES coins(id),
    
    -- Entry
    entry_time TIMESTAMP NOT NULL,
    entry_price FLOAT NOT NULL,
    entry_score FLOAT NOT NULL,
    position_size_usd FLOAT NOT NULL,
    
    -- Exit
    exit_time TIMESTAMP,
    exit_price FLOAT,
    exit_reason VARCHAR(50),
    
    -- Performance
    pnl_usd FLOAT,
    pnl_pct FLOAT,
    max_profit_pct FLOAT,
    max_drawdown_pct FLOAT,
    hold_duration_min FLOAT,
    
    -- Classification
    is_win BOOLEAN,
    outcome_category VARCHAR(20),  -- pump, profit, small_win, small_loss, stop_loss, rug
    
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indices
CREATE INDEX IF NOT EXISTS idx_sim_outcomes_coin_id ON simulation_outcomes(coin_id);
CREATE INDEX IF NOT EXISTS idx_sim_outcomes_entry_time ON simulation_outcomes(entry_time);
CREATE INDEX IF NOT EXISTS idx_sim_outcomes_outcome ON simulation_outcomes(outcome_category);


-- ============================================
-- SUMMARY
-- ============================================
-- This schema supports:
-- 1. Storing coin discoveries and market data
-- 2. Time-series features for ML training
-- 3. Ground truth labels for supervised learning
-- 4. Trade execution logs
-- 5. Run metadata and performance tracking
-- 6. Model versioning and registry
-- 7. Evaluation results

-- NEXT STEPS:
-- 1. Run this SQL file to create all tables
-- 2. Use etl.py to import Beta.2 data
-- 3. Use feature_engineer to compute features
-- 4. Use model_core to train models
-- 5. Use sim_engine to run live simulations

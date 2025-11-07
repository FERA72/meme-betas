-- db/schema.sql
-- BETA.4 DATABASE SCHEMA
--
-- === WHAT THIS IS ===
-- Complete PostgreSQL schema for beta.4 trading system.
--
-- === TABLES ===
-- 1. tokens - Discovered tokens and metadata
-- 2. features - Token features (for ML ranking)
-- 3. trades - Executed trades
-- 4. positions - Active positions
-- 5. smart_wallets - Tracked profitable wallets
-- 6. scanner_runs - Scanner execution logs
-- 7. risk_assessments - Risk scoring history
-- 8. performance_metrics - Daily/weekly performance
--
-- === USAGE ===
-- Run this to initialize database:
-- psql -U postgres -d beta4_trading -f db/schema.sql

-- ============================================================================
-- EXTENSIONS
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- ============================================================================
-- ENUM TYPES
-- ============================================================================

-- Token sources
CREATE TYPE token_source AS ENUM (
    'pumpfun',      -- Pump.fun bonding curve
    'raydium',      -- Raydium DEX
    'orca',         -- Orca DEX
    'jupiter'       -- Jupiter aggregator
);

-- Risk levels
CREATE TYPE risk_level AS ENUM (
    'LOW',
    'MEDIUM',
    'HIGH',
    'CRITICAL'
);

-- Trade actions
CREATE TYPE trade_action AS ENUM (
    'BUY',
    'SELL',
    'STOP_LOSS',
    'TAKE_PROFIT',
    'TRAIL_STOP'
);

-- Trade status
CREATE TYPE trade_status AS ENUM (
    'PENDING',
    'EXECUTED',
    'FAILED',
    'CANCELLED'
);

-- Position status
CREATE TYPE position_status AS ENUM (
    'ACTIVE',
    'CLOSED',
    'STOPPED'
);

-- ============================================================================
-- TABLE: tokens
-- ============================================================================
-- Stores all discovered tokens with metadata

CREATE TABLE IF NOT EXISTS tokens (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- Token identification
    mint VARCHAR(44) NOT NULL UNIQUE,           -- Solana mint address
    symbol VARCHAR(20),                         -- Token symbol (e.g., PEPE)
    name VARCHAR(100),                          -- Token name
    source token_source NOT NULL,               -- Where discovered
    
    -- Discovery info
    discovered_at TIMESTAMP NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP,                       -- Token creation time
    deployer VARCHAR(44),                       -- Deployer wallet
    
    -- Current state
    price_usd DECIMAL(20, 10),                  -- Current price
    market_cap_usd DECIMAL(20, 2),              -- Market cap
    liquidity_usd DECIMAL(20, 2),               -- Total liquidity
    volume_24h_usd DECIMAL(20, 2),              -- 24h volume
    holders INTEGER,                            -- Number of holders
    
    -- Pump.fun specific
    bonding_curve_progress DECIMAL(5, 2),       -- 0-100%
    bonding_curve_sol_collected DECIMAL(20, 4), -- SOL in curve
    bonding_curve_graduated BOOLEAN DEFAULT FALSE,
    graduated_at TIMESTAMP,
    
    -- Risk info
    current_risk_level risk_level,
    honeypot_detected BOOLEAN DEFAULT FALSE,
    is_mintable BOOLEAN,
    is_freezable BOOLEAN,
    
    -- Metadata
    logo_uri TEXT,
    website TEXT,
    twitter TEXT,
    telegram TEXT,
    
    -- Tracking
    last_updated TIMESTAMP NOT NULL DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE,
    notes TEXT,
    
    -- Indexes
    CONSTRAINT valid_mint_address CHECK (LENGTH(mint) = 44)
);

-- Indexes for tokens table
CREATE INDEX idx_tokens_mint ON tokens(mint);
CREATE INDEX idx_tokens_source ON tokens(source);
CREATE INDEX idx_tokens_discovered_at ON tokens(discovered_at DESC);
CREATE INDEX idx_tokens_risk_level ON tokens(current_risk_level);
CREATE INDEX idx_tokens_active ON tokens(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_tokens_pumpfun ON tokens(source) WHERE source = 'pumpfun';

-- ============================================================================
-- TABLE: features
-- ============================================================================
-- Stores extracted features for ML ranking

CREATE TABLE IF NOT EXISTS features (
    -- Primary key
    id SERIAL PRIMARY KEY,
    token_id INTEGER NOT NULL REFERENCES tokens(id) ON DELETE CASCADE,
    
    -- Timestamp
    extracted_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Price & Market
    price_usd DECIMAL(20, 10),
    market_cap_usd DECIMAL(20, 2),
    fdv_usd DECIMAL(20, 2),
    liquidity_usd DECIMAL(20, 2),
    volume_24h_usd DECIMAL(20, 2),
    fdv_to_liq_ratio DECIMAL(10, 4),
    vol_to_liq_ratio DECIMAL(10, 4),
    
    -- Trading Activity
    buys_24h INTEGER,
    sells_24h INTEGER,
    buy_sell_ratio DECIMAL(10, 4),
    unique_buyers INTEGER,
    unique_sellers INTEGER,
    buyer_momentum DECIMAL(10, 4),
    
    -- Holders
    total_holders INTEGER,
    top5_holder_pct DECIMAL(5, 2),
    top10_holder_pct DECIMAL(5, 2),
    holder_concentration_gini DECIMAL(5, 4),
    
    -- Smart Money
    smart_wallet_count INTEGER DEFAULT 0,
    smart_wallet_mean_pnl DECIMAL(10, 4),
    smart_wallet_edge_count INTEGER DEFAULT 0,
    smart_money_score DECIMAL(10, 4),
    
    -- Security
    is_honeypot BOOLEAN DEFAULT FALSE,
    is_mintable BOOLEAN DEFAULT FALSE,
    is_freezable BOOLEAN DEFAULT FALSE,
    sell_fee DECIMAL(5, 4),
    buy_fee DECIMAL(5, 4),
    owner_percentage DECIMAL(5, 2),
    
    -- Pump.fun Specific
    bonding_curve_progress DECIMAL(5, 2),
    bonding_curve_sol_collected DECIMAL(20, 4),
    bonding_curve_velocity DECIMAL(10, 4),     -- % per minute
    
    -- Age
    age_seconds INTEGER,
    age_minutes DECIMAL(10, 2),
    
    -- Risk Assessment
    risk_level risk_level,
    risk_score DECIMAL(10, 4),
    warning_count INTEGER DEFAULT 0,
    
    -- Indexes
    CONSTRAINT fk_features_token FOREIGN KEY (token_id) REFERENCES tokens(id) ON DELETE CASCADE
);

-- Indexes for features table
CREATE INDEX idx_features_token_id ON features(token_id);
CREATE INDEX idx_features_extracted_at ON features(extracted_at DESC);
CREATE INDEX idx_features_risk_level ON features(risk_level);
CREATE INDEX idx_features_smart_score ON features(smart_money_score DESC);
CREATE INDEX idx_features_bonding_progress ON features(bonding_curve_progress);

-- ============================================================================
-- TABLE: trades
-- ============================================================================
-- Stores all executed trades

CREATE TABLE IF NOT EXISTS trades (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- References
    token_id INTEGER NOT NULL REFERENCES tokens(id) ON DELETE CASCADE,
    position_id INTEGER,  -- Will reference positions(id)
    
    -- Trade details
    action trade_action NOT NULL,
    status trade_status NOT NULL DEFAULT 'PENDING',
    
    -- Execution
    executed_at TIMESTAMP,
    signature VARCHAR(88),                      -- Transaction signature
    
    -- Amounts
    amount_usd DECIMAL(20, 4),                  -- USD amount
    amount_sol DECIMAL(20, 6),                  -- SOL amount
    amount_tokens DECIMAL(30, 2),               -- Token amount
    
    -- Prices
    expected_price DECIMAL(20, 10),             -- Expected price
    actual_price DECIMAL(20, 10),               -- Actual execution price
    slippage_pct DECIMAL(10, 4),                -- Slippage %
    
    -- Fees
    network_fee_sol DECIMAL(20, 6),             -- Network fee
    priority_fee_sol DECIMAL(20, 6),            -- Jito tip
    trading_fee_usd DECIMAL(20, 4),             -- Trading fee
    total_fees_usd DECIMAL(20, 4),              -- Total fees
    
    -- Context
    entry_reason TEXT,                          -- Why we entered
    exit_reason TEXT,                           -- Why we exited
    risk_level risk_level,                      -- Risk at trade time
    
    -- Performance (for exits)
    entry_price DECIMAL(20, 10),                -- Entry price (for exits)
    pnl_usd DECIMAL(20, 4),                     -- Profit/loss in USD
    pnl_pct DECIMAL(10, 4),                     -- Profit/loss %
    hold_duration_sec INTEGER,                  -- How long held
    
    -- Metadata
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    notes TEXT
);

-- Indexes for trades table
CREATE INDEX idx_trades_token_id ON trades(token_id);
CREATE INDEX idx_trades_position_id ON trades(position_id);
CREATE INDEX idx_trades_action ON trades(action);
CREATE INDEX idx_trades_status ON trades(status);
CREATE INDEX idx_trades_executed_at ON trades(executed_at DESC);
CREATE INDEX idx_trades_pnl ON trades(pnl_usd DESC) WHERE pnl_usd IS NOT NULL;

-- ============================================================================
-- TABLE: positions
-- ============================================================================
-- Stores active and closed positions

CREATE TABLE IF NOT EXISTS positions (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- References
    token_id INTEGER NOT NULL REFERENCES tokens(id) ON DELETE CASCADE,
    
    -- Status
    status position_status NOT NULL DEFAULT 'ACTIVE',
    
    -- Entry
    opened_at TIMESTAMP NOT NULL DEFAULT NOW(),
    entry_price DECIMAL(20, 10) NOT NULL,
    entry_amount_usd DECIMAL(20, 4) NOT NULL,
    entry_amount_tokens DECIMAL(30, 2) NOT NULL,
    entry_risk_level risk_level NOT NULL,
    
    -- Current state
    current_price DECIMAL(20, 10),
    current_value_usd DECIMAL(20, 4),
    remaining_tokens DECIMAL(30, 2),
    
    -- Scaling (micro-entries)
    entry_1_usd DECIMAL(20, 4),
    entry_1_price DECIMAL(20, 10),
    entry_1_at TIMESTAMP,
    entry_2_usd DECIMAL(20, 4),
    entry_2_price DECIMAL(20, 10),
    entry_2_at TIMESTAMP,
    entry_3_usd DECIMAL(20, 4),
    entry_3_price DECIMAL(20, 10),
    entry_3_at TIMESTAMP,
    
    -- Exits
    scale_out_1_done BOOLEAN DEFAULT FALSE,
    scale_out_1_at TIMESTAMP,
    scale_out_1_pct DECIMAL(5, 2),
    scale_out_2_done BOOLEAN DEFAULT FALSE,
    scale_out_2_at TIMESTAMP,
    scale_out_2_pct DECIMAL(5, 2),
    
    -- Stops
    stop_loss_price DECIMAL(20, 10),
    stop_loss_updated_at TIMESTAMP,
    trailing_stop_distance DECIMAL(10, 4),
    highest_price_seen DECIMAL(20, 10),
    
    -- Close
    closed_at TIMESTAMP,
    close_reason TEXT,
    
    -- Performance
    total_invested_usd DECIMAL(20, 4),          -- Total USD invested
    total_returned_usd DECIMAL(20, 4),          -- Total USD returned
    realized_pnl_usd DECIMAL(20, 4),            -- Realized P&L
    unrealized_pnl_usd DECIMAL(20, 4),          -- Unrealized P&L
    total_pnl_usd DECIMAL(20, 4),               -- Total P&L
    pnl_pct DECIMAL(10, 4),                     -- Total P&L %
    hold_duration_sec INTEGER,                  -- How long held
    
    -- Re-entry tracking
    reentry_count INTEGER DEFAULT 0,
    reentry_allowed BOOLEAN DEFAULT TRUE,
    
    -- Metadata
    notes TEXT
);

-- Indexes for positions table
CREATE INDEX idx_positions_token_id ON positions(token_id);
CREATE INDEX idx_positions_status ON positions(status);
CREATE INDEX idx_positions_opened_at ON positions(opened_at DESC);
CREATE INDEX idx_positions_active ON positions(status) WHERE status = 'ACTIVE';
CREATE INDEX idx_positions_pnl ON positions(total_pnl_usd DESC) WHERE status = 'CLOSED';

-- Add foreign key from trades to positions
ALTER TABLE trades ADD CONSTRAINT fk_trades_position 
    FOREIGN KEY (position_id) REFERENCES positions(id) ON DELETE SET NULL;

-- ============================================================================
-- TABLE: smart_wallets
-- ============================================================================
-- Tracks profitable wallets to follow

CREATE TABLE IF NOT EXISTS smart_wallets (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- Wallet
    wallet_address VARCHAR(44) NOT NULL UNIQUE,
    
    -- Performance
    total_trades INTEGER DEFAULT 0,
    winning_trades INTEGER DEFAULT 0,
    losing_trades INTEGER DEFAULT 0,
    win_rate DECIMAL(5, 4),                     -- 0-1
    
    -- P&L
    total_pnl_usd DECIMAL(20, 4) DEFAULT 0,
    avg_pnl_usd DECIMAL(20, 4),
    max_win_usd DECIMAL(20, 4),
    max_loss_usd DECIMAL(20, 4),
    pnl_zscore DECIMAL(10, 4),                  -- Z-score vs all wallets
    
    -- ROI
    avg_roi_pct DECIMAL(10, 4),
    max_roi_pct DECIMAL(10, 4),
    
    -- Smart money score
    smart_money_score DECIMAL(10, 4),
    
    -- Tracking
    first_seen_at TIMESTAMP NOT NULL DEFAULT NOW(),
    last_trade_at TIMESTAMP,
    last_updated TIMESTAMP NOT NULL DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE,
    
    -- Notes
    tags TEXT[],
    notes TEXT
);

-- Indexes for smart_wallets table
CREATE INDEX idx_smart_wallets_address ON smart_wallets(wallet_address);
CREATE INDEX idx_smart_wallets_score ON smart_wallets(smart_money_score DESC);
CREATE INDEX idx_smart_wallets_pnl ON smart_wallets(total_pnl_usd DESC);
CREATE INDEX idx_smart_wallets_active ON smart_wallets(is_active) WHERE is_active = TRUE;

-- ============================================================================
-- TABLE: smart_wallet_trades
-- ============================================================================
-- Links smart wallets to token trades

CREATE TABLE IF NOT EXISTS smart_wallet_trades (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- References
    smart_wallet_id INTEGER NOT NULL REFERENCES smart_wallets(id) ON DELETE CASCADE,
    token_id INTEGER NOT NULL REFERENCES tokens(id) ON DELETE CASCADE,
    
    -- Trade details
    entry_at TIMESTAMP NOT NULL,
    entry_price DECIMAL(20, 10),
    exit_at TIMESTAMP,
    exit_price DECIMAL(20, 10),
    
    -- Performance
    pnl_pct DECIMAL(10, 4),
    hold_duration_sec INTEGER,
    
    -- Metadata
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_smart_wallet_trades_wallet ON smart_wallet_trades(smart_wallet_id);
CREATE INDEX idx_smart_wallet_trades_token ON smart_wallet_trades(token_id);
CREATE INDEX idx_smart_wallet_trades_entry_at ON smart_wallet_trades(entry_at DESC);

-- ============================================================================
-- TABLE: scanner_runs
-- ============================================================================
-- Logs scanner execution

CREATE TABLE IF NOT EXISTS scanner_runs (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- Scanner info
    scanner_type VARCHAR(20) NOT NULL,          -- pumpfun, raydium, etc.
    started_at TIMESTAMP NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP,
    
    -- Results
    tokens_discovered INTEGER DEFAULT 0,
    tokens_analyzed INTEGER DEFAULT 0,
    tokens_forwarded INTEGER DEFAULT 0,
    tokens_rejected INTEGER DEFAULT 0,
    
    -- Performance
    duration_sec INTEGER,
    avg_analysis_time_sec DECIMAL(10, 4),
    
    -- Status
    status VARCHAR(20),                         -- running, completed, failed
    error_message TEXT,
    
    -- Metadata
    notes TEXT
);

-- Indexes
CREATE INDEX idx_scanner_runs_started_at ON scanner_runs(started_at DESC);
CREATE INDEX idx_scanner_runs_scanner_type ON scanner_runs(scanner_type);

-- ============================================================================
-- TABLE: risk_assessments
-- ============================================================================
-- Stores risk scoring history for analysis

CREATE TABLE IF NOT EXISTS risk_assessments (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- References
    token_id INTEGER NOT NULL REFERENCES tokens(id) ON DELETE CASCADE,
    
    -- Assessment
    assessed_at TIMESTAMP NOT NULL DEFAULT NOW(),
    risk_level risk_level NOT NULL,
    risk_score DECIMAL(10, 4),
    
    -- Warnings
    warnings JSONB,                             -- Array of warning objects
    warning_count INTEGER DEFAULT 0,
    
    -- Details
    details JSONB,                              -- Full assessment details
    
    -- Metadata
    notes TEXT
);

-- Indexes
CREATE INDEX idx_risk_assessments_token_id ON risk_assessments(token_id);
CREATE INDEX idx_risk_assessments_assessed_at ON risk_assessments(assessed_at DESC);
CREATE INDEX idx_risk_assessments_risk_level ON risk_assessments(risk_level);

-- ============================================================================
-- TABLE: performance_metrics
-- ============================================================================
-- Aggregated performance metrics by day/week

CREATE TABLE IF NOT EXISTS performance_metrics (
    -- Primary key
    id SERIAL PRIMARY KEY,
    
    -- Period
    period_type VARCHAR(10) NOT NULL,           -- daily, weekly, monthly
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    
    -- Trading activity
    total_trades INTEGER DEFAULT 0,
    winning_trades INTEGER DEFAULT 0,
    losing_trades INTEGER DEFAULT 0,
    win_rate DECIMAL(5, 4),
    
    -- P&L
    total_pnl_usd DECIMAL(20, 4) DEFAULT 0,
    avg_win_usd DECIMAL(20, 4),
    avg_loss_usd DECIMAL(20, 4),
    max_win_usd DECIMAL(20, 4),
    max_loss_usd DECIMAL(20, 4),
    profit_factor DECIMAL(10, 4),               -- Total wins / Total losses
    
    -- Bankroll
    starting_balance_usd DECIMAL(20, 4),
    ending_balance_usd DECIMAL(20, 4),
    peak_balance_usd DECIMAL(20, 4),
    max_drawdown_usd DECIMAL(20, 4),
    max_drawdown_pct DECIMAL(5, 4),
    
    -- Risk metrics
    sharpe_ratio DECIMAL(10, 4),
    sortino_ratio DECIMAL(10, 4),
    
    -- Metadata
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Unique constraint
    UNIQUE(period_type, period_start)
);

-- Indexes
CREATE INDEX idx_performance_metrics_period ON performance_metrics(period_type, period_start DESC);

-- ============================================================================
-- VIEWS
-- ============================================================================

-- Active positions with current P&L
CREATE OR REPLACE VIEW v_active_positions AS
SELECT 
    p.*,
    t.mint,
    t.symbol,
    t.source,
    t.price_usd as current_token_price,
    (p.remaining_tokens * t.price_usd - p.total_invested_usd + COALESCE(p.total_returned_usd, 0)) as current_unrealized_pnl,
    ((p.remaining_tokens * t.price_usd - p.total_invested_usd + COALESCE(p.total_returned_usd, 0)) / NULLIF(p.total_invested_usd, 0)) * 100 as current_pnl_pct
FROM positions p
JOIN tokens t ON p.token_id = t.id
WHERE p.status = 'ACTIVE';

-- Daily performance summary
CREATE OR REPLACE VIEW v_daily_performance AS
SELECT 
    DATE(executed_at) as trade_date,
    COUNT(*) as total_trades,
    COUNT(*) FILTER (WHERE pnl_usd > 0) as winning_trades,
    COUNT(*) FILTER (WHERE pnl_usd < 0) as losing_trades,
    SUM(pnl_usd) as total_pnl,
    AVG(pnl_usd) FILTER (WHERE pnl_usd > 0) as avg_win,
    AVG(pnl_usd) FILTER (WHERE pnl_usd < 0) as avg_loss,
    MAX(pnl_usd) as max_win,
    MIN(pnl_usd) as max_loss
FROM trades
WHERE status = 'EXECUTED' AND action = 'SELL' AND pnl_usd IS NOT NULL
GROUP BY DATE(executed_at)
ORDER BY trade_date DESC;

-- Top performing tokens
CREATE OR REPLACE VIEW v_top_tokens AS
SELECT 
    t.mint,
    t.symbol,
    t.source,
    COUNT(DISTINCT p.id) as positions_count,
    AVG(p.pnl_pct) as avg_pnl_pct,
    SUM(p.total_pnl_usd) as total_pnl_usd,
    AVG(p.hold_duration_sec) / 60 as avg_hold_minutes
FROM tokens t
JOIN positions p ON t.id = p.token_id
WHERE p.status = 'CLOSED'
GROUP BY t.id, t.mint, t.symbol, t.source
HAVING COUNT(DISTINCT p.id) >= 1
ORDER BY total_pnl_usd DESC;

-- ============================================================================
-- FUNCTIONS
-- ============================================================================

-- Update last_updated timestamp
CREATE OR REPLACE FUNCTION update_last_updated()
RETURNS TRIGGER AS $$
BEGIN
    NEW.last_updated = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create triggers for last_updated
CREATE TRIGGER tokens_last_updated
    BEFORE UPDATE ON tokens
    FOR EACH ROW
    EXECUTE FUNCTION update_last_updated();

CREATE TRIGGER smart_wallets_last_updated
    BEFORE UPDATE ON smart_wallets
    FOR EACH ROW
    EXECUTE FUNCTION update_last_updated();

-- ============================================================================
-- GRANTS (if needed)
-- ============================================================================

-- Grant permissions to your app user (uncomment if needed)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO beta4_user;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO beta4_user;

-- ============================================================================
-- COMPLETED
-- ============================================================================

-- Log successful schema creation
DO $$
BEGIN
    RAISE NOTICE 'Beta.4 database schema created successfully!';
    RAISE NOTICE 'Tables: tokens, features, trades, positions, smart_wallets, smart_wallet_trades, scanner_runs, risk_assessments, performance_metrics';
    RAISE NOTICE 'Views: v_active_positions, v_daily_performance, v_top_tokens';
END $$;

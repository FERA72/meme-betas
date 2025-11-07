# core/store.py
# Advanced database with normalized schema
import sqlite3
import json
import time
from typing import Dict, Optional, List, Any, Tuple
from datetime import datetime, timedelta

DB_PATH = "freshbot_advanced.sqlite3"
_conn = None

def _init(conn):
    """Initialize normalized database schema"""
    c = conn.cursor()
    
    # Tokens table (base token info)
    c.execute("""CREATE TABLE IF NOT EXISTS tokens (
        mint TEXT PRIMARY KEY,
        symbol TEXT,
        decimals INTEGER,
        first_seen_at INTEGER NOT NULL,
        last_updated INTEGER NOT NULL
    )""")
    
    # Pairs table (trading pairs)
    c.execute("""CREATE TABLE IF NOT EXISTS pairs (
        pair_address TEXT PRIMARY KEY,
        mint TEXT NOT NULL,
        dex TEXT,
        created_at INTEGER,
        FOREIGN KEY (mint) REFERENCES tokens(mint)
    )""")
    
    # Signals table (full snapshots when posted)
    c.execute("""CREATE TABLE IF NOT EXISTS signals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pair_address TEXT NOT NULL,
        mint TEXT NOT NULL,
        created_at INTEGER NOT NULL,
        features_json TEXT NOT NULL,
        score REAL NOT NULL,
        regime TEXT NOT NULL,
        risk_flags TEXT,
        risk_score INTEGER,
        posted INTEGER DEFAULT 1,
        FOREIGN KEY (pair_address) REFERENCES pairs(pair_address),
        FOREIGN KEY (mint) REFERENCES tokens(mint)
    )""")
    
    # Posts table (tracks what we posted and when)
    c.execute("""CREATE TABLE IF NOT EXISTS posts (
        signal_id INTEGER PRIMARY KEY,
        mint TEXT NOT NULL,
        posted_at INTEGER NOT NULL,
        score REAL NOT NULL,
        cooldown_until INTEGER NOT NULL,
        FOREIGN KEY (signal_id) REFERENCES signals(id),
        FOREIGN KEY (mint) REFERENCES tokens(mint)
    )""")
    
    # Outcomes table (paper trading results)
    c.execute("""CREATE TABLE IF NOT EXISTS outcomes (
        signal_id INTEGER NOT NULL,
        evaluated_at INTEGER NOT NULL,
        ret_5m REAL,
        ret_15m REAL,
        ret_60m REAL,
        ret_4h REAL,
        ret_24h REAL,
        max_drawdown REAL,
        max_runup REAL,
        PRIMARY KEY (signal_id, evaluated_at),
        FOREIGN KEY (signal_id) REFERENCES signals(id)
    )""")
    
    # Seen signatures (dedupe)
    c.execute("""CREATE TABLE IF NOT EXISTS seen_signatures (
        signature TEXT PRIMARY KEY,
        seen_at INTEGER NOT NULL
    )""")
    
    # Create indexes for performance
    c.execute("CREATE INDEX IF NOT EXISTS idx_signals_mint ON signals(mint)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_signals_created ON signals(created_at)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_signals_regime ON signals(regime)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_posts_mint ON posts(mint)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_posts_cooldown ON posts(cooldown_until)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_outcomes_signal ON outcomes(signal_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_outcomes_eval ON outcomes(evaluated_at)")
    
    conn.commit()

def conn():
    """Get or create database connection"""
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _init(_conn)
    return _conn

# === Signature tracking ===

def is_signature_seen(signature: str) -> bool:
    """Check if we've processed this transaction"""
    cur = conn().execute(
        "SELECT 1 FROM seen_signatures WHERE signature = ?",
        (signature,)
    )
    return cur.fetchone() is not None

def mark_signature_seen(signature: str):
    """Mark transaction as processed"""
    conn().execute(
        "INSERT OR IGNORE INTO seen_signatures(signature, seen_at) VALUES (?, ?)",
        (signature, int(time.time()))
    )
    conn().commit()

# === Token management ===

def upsert_token(mint: str, symbol: str, decimals: int = 9):
    """Insert or update token info"""
    now = int(time.time())
    conn().execute("""
        INSERT INTO tokens(mint, symbol, decimals, first_seen_at, last_updated)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(mint) DO UPDATE SET
            symbol = excluded.symbol,
            last_updated = excluded.last_updated
    """, (mint, symbol, decimals, now, now))
    conn().commit()

def upsert_pair(pair_address: str, mint: str, dex: str = "Raydium", created_at: Optional[int] = None):
    """Insert or update pair info"""
    if created_at is None:
        created_at = int(time.time())
    
    conn().execute("""
        INSERT INTO pairs(pair_address, mint, dex, created_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(pair_address) DO UPDATE SET
            mint = excluded.mint,
            dex = excluded.dex
    """, (pair_address, mint, dex, created_at))
    conn().commit()

# === Signal management ===

def insert_signal(
    pair_address: str,
    mint: str,
    features: Dict,
    score: float,
    regime: str,
    risk_flags: List[str],
    risk_score: int
) -> int:
    """
    Insert a signal snapshot.
    Returns signal_id.
    """
    features_json = json.dumps(features)
    risk_flags_str = json.dumps(risk_flags)
    
    cur = conn().execute("""
        INSERT INTO signals(
            pair_address, mint, created_at, features_json,
            score, regime, risk_flags, risk_score
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        pair_address, mint, int(time.time()), features_json,
        score, regime, risk_flags_str, risk_score
    ))
    conn().commit()
    return cur.lastrowid

# === Post tracking with cooldown ===

def can_post_mint(mint: str, cooldown_minutes: float) -> Tuple[bool, Optional[float]]:
    """
    Check if we can post this mint (cooldown expired).
    
    Returns:
        (can_post, last_score_or_None)
    """
    now = int(time.time())
    
    cur = conn().execute("""
        SELECT score, cooldown_until
        FROM posts
        WHERE mint = ?
        ORDER BY posted_at DESC
        LIMIT 1
    """, (mint,))
    
    row = cur.fetchone()
    if row is None:
        return True, None
    
    last_score = row["score"]
    cooldown_until = row["cooldown_until"]
    
    if now < cooldown_until:
        return False, last_score
    
    return True, last_score

def should_repost(
    mint: str,
    new_score: float,
    score_bump: float,
    cooldown_minutes: float
) -> Tuple[bool, Optional[float]]:
    """
    Check if we should post/repost this mint.
    
    Returns:
        (should_post, last_score_or_None)
    """
    can_post, last_score = can_post_mint(mint, cooldown_minutes)
    
    if not can_post:
        # Still in cooldown
        return False, last_score
    
    if last_score is None:
        # Never posted before
        return True, None
    
    # Check if score improved enough
    if new_score >= last_score + score_bump:
        return True, last_score
    
    return False, last_score

def mark_posted(signal_id: int, mint: str, score: float, cooldown_minutes: float):
    """Mark a signal as posted with cooldown"""
    now = int(time.time())
    cooldown_until = now + int(cooldown_minutes * 60)
    
    conn().execute("""
        INSERT INTO posts(signal_id, mint, posted_at, score, cooldown_until)
        VALUES (?, ?, ?, ?, ?)
    """, (signal_id, mint, now, score, cooldown_until))
    conn().commit()

# === Outcomes tracking ===

def get_signal_features(signal_id: int) -> Optional[Dict]:
    """Get original features for a signal"""
    cur = conn().execute(
        "SELECT features_json FROM signals WHERE id = ?",
        (signal_id,)
    )
    row = cur.fetchone()
    if row:
        return json.loads(row["features_json"])
    return None

def upsert_outcome(
    signal_id: int,
    ret_5m: Optional[float] = None,
    ret_15m: Optional[float] = None,
    ret_60m: Optional[float] = None,
    ret_4h: Optional[float] = None,
    ret_24h: Optional[float] = None,
    max_dd: Optional[float] = None,
    max_runup: Optional[float] = None
):
    """Insert or update outcome for a signal"""
    now = int(time.time())
    
    conn().execute("""
        INSERT INTO outcomes(
            signal_id, evaluated_at,
            ret_5m, ret_15m, ret_60m, ret_4h, ret_24h,
            max_drawdown, max_runup
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(signal_id, evaluated_at) DO UPDATE SET
            ret_5m = COALESCE(excluded.ret_5m, ret_5m),
            ret_15m = COALESCE(excluded.ret_15m, ret_15m),
            ret_60m = COALESCE(excluded.ret_60m, ret_60m),
            ret_4h = COALESCE(excluded.ret_4h, ret_4h),
            ret_24h = COALESCE(excluded.ret_24h, ret_24h),
            max_drawdown = COALESCE(excluded.max_drawdown, max_drawdown),
            max_runup = COALESCE(excluded.max_runup, max_runup)
    """, (signal_id, now, ret_5m, ret_15m, ret_60m, ret_4h, ret_24h, max_dd, max_runup))
    conn().commit()

def get_recent_signals(hours_back: int = 24) -> List[Dict]:
    """Get recent signals for outcome tracking"""
    cutoff = int(time.time()) - hours_back * 3600
    
    cur = conn().execute("""
        SELECT s.id, s.mint, s.pair_address, s.created_at, s.features_json, s.score, s.regime
        FROM signals s
        WHERE s.created_at >= ?
        ORDER BY s.created_at DESC
    """, (cutoff,))
    
    return [dict(row) for row in cur.fetchall()]

# === Analytics queries ===

def get_signals_by_regime(regime: str, limit: int = 100) -> List[Dict]:
    """Get signals by regime for analysis"""
    cur = conn().execute("""
        SELECT s.*, o.ret_5m, o.ret_15m, o.ret_60m
        FROM signals s
        LEFT JOIN outcomes o ON s.id = o.signal_id
        WHERE s.regime = ?
        ORDER BY s.created_at DESC
        LIMIT ?
    """, (regime, limit))
    
    return [dict(row) for row in cur.fetchall()]

def get_signals_by_score_range(min_score: float, max_score: float, limit: int = 100) -> List[Dict]:
    """Get signals in score range for calibration analysis"""
    cur = conn().execute("""
        SELECT s.*, o.ret_5m, o.ret_15m, o.ret_60m
        FROM signals s
        LEFT JOIN outcomes o ON s.id = o.signal_id
        WHERE s.score >= ? AND s.score < ?
        ORDER BY s.created_at DESC
        LIMIT ?
    """, (min_score, max_score, limit))
    
    return [dict(row) for row in cur.fetchall()]

def get_win_rate_by_regime(hours_back: int = 168) -> Dict[str, float]:
    """
    Calculate win rate by regime (rolling 7 days).
    Win = ret_60m > 10%
    """
    cutoff = int(time.time()) - hours_back * 3600
    
    cur = conn().execute("""
        SELECT 
            s.regime,
            COUNT(*) as total,
            SUM(CASE WHEN o.ret_60m > 10 THEN 1 ELSE 0 END) as wins
        FROM signals s
        JOIN outcomes o ON s.id = o.signal_id
        WHERE s.created_at >= ?
        GROUP BY s.regime
    """, (cutoff,))
    
    results = {}
    for row in cur.fetchall():
        regime = row["regime"]
        total = row["total"]
        wins = row["wins"]
        win_rate = (wins / total * 100) if total > 0 else 0
        results[regime] = win_rate
    
    return results

# === Cleanup ===

def cleanup_old_signatures(days_old: int = 7):
    """Remove old seen signatures to keep DB lean"""
    cutoff = int(time.time()) - days_old * 86400
    conn().execute(
        "DELETE FROM seen_signatures WHERE seen_at < ?",
        (cutoff,)
    )
    conn().commit()

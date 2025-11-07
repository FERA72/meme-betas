# core/store.py
# SQLite database storage for tracking seen tokens and preventing duplicates
import sqlite3
import time

# Database file path
DB_PATH = "freshbot.sqlite3"
_conn = None

def _init(conn):
    """Initialize database tables if they don't exist"""
    c = conn.cursor()
    
    # Table for tracking seen transaction signatures
    c.execute("""CREATE TABLE IF NOT EXISTS seen (
        key TEXT PRIMARY KEY,
        ts  INTEGER NOT NULL
    )""")
    
    # Table for tracking posted tokens with their scores
    c.execute("""CREATE TABLE IF NOT EXISTS posts (
        mint  TEXT PRIMARY KEY,
        ts    INTEGER NOT NULL,
        score REAL   NOT NULL
    )""")
    
    # Table for storing signal snapshots (market data when posted)
    c.execute("""CREATE TABLE IF NOT EXISTS signals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts INTEGER NOT NULL,
        mint TEXT NOT NULL,
        symbol TEXT,
        pair_url TEXT,
        price_usd REAL,
        liq_usd REAL,
        fdv_usd REAL,
        age_min REAL,
        score REAL,
        score_parts TEXT,
        tx_m5_buys INTEGER,  tx_m5_sells INTEGER,
        tx_m15_buys INTEGER, tx_m15_sells INTEGER,
        tx_h1_buys INTEGER,  tx_h1_sells INTEGER,
        vol_m5_usd REAL, vol_m15_usd REAL, vol_h1_usd REAL
    )""")
    
    # Table for tracking outcomes (paper trading results)
    c.execute("""CREATE TABLE IF NOT EXISTS outcomes (
        signal_id INTEGER NOT NULL,
        horizon   TEXT NOT NULL,
        t0_price  REAL NOT NULL,
        price_now REAL NOT NULL,
        ret_pct   REAL NOT NULL,
        updated_ts INTEGER NOT NULL,
        PRIMARY KEY (signal_id, horizon),
        FOREIGN KEY (signal_id) REFERENCES signals(id) ON DELETE CASCADE
    )""")
    
    conn.commit()

def conn():
    """Get or create database connection"""
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row  # Return rows as dicts
        _init(_conn)
    return _conn

# === Signature tracking (prevent reprocessing same transactions) ===

def mark_seen(key: str):
    """Mark a signature as seen"""
    conn().execute(
        "INSERT OR IGNORE INTO seen(key, ts) VALUES (?, ?)",
        (key, int(time.time()))
    )
    conn().commit()

def is_seen(key: str) -> bool:
    """Check if a signature has been seen before"""
    cur = conn().execute("SELECT 1 FROM seen WHERE key=?", (key,))
    return cur.fetchone() is not None

# === Post tracking (prevent duplicate Discord posts) ===

def get_last_post(mint: str):
    """Get the last post record for a mint (timestamp, score)"""
    cur = conn().execute("SELECT ts, score FROM posts WHERE mint=?", (mint,))
    return cur.fetchone()

def mark_posted(mint: str, score: float):
    """Record that we posted a token with a given score"""
    conn().execute(
        "INSERT OR REPLACE INTO posts(mint, ts, score) VALUES (?, ?, ?)",
        (mint, int(time.time()), float(score))
    )
    conn().commit()

def should_post(mint: str, new_score: float, bump: float):
    """
    Check if we should post this token.
    Returns (should_post_bool, last_score_or_None).
    
    Rules:
    - Always post if never posted before
    - Only repost if score improved by >= bump
    """
    row = get_last_post(mint)
    if row is None:
        return True, None
    
    _, last = row
    return (new_score >= float(last) + bump), float(last)

# === Signal snapshots (analytics) ===

def insert_signal(s: dict) -> int:
    """Insert a signal snapshot and return its ID"""
    q = """INSERT INTO signals (
        ts, mint, symbol, pair_url, price_usd, liq_usd, fdv_usd, age_min,
        score, score_parts,
        tx_m5_buys, tx_m5_sells, tx_m15_buys, tx_m15_sells, tx_h1_buys, tx_h1_sells,
        vol_m5_usd, vol_m15_usd, vol_h1_usd
    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""
    
    cur = conn().execute(q, (
        s["ts"], s["mint"], s.get("symbol"), s.get("pair_url"),
        s.get("price_usd"), s.get("liq_usd"), s.get("fdv_usd"), s.get("age_min"),
        s.get("score"), s.get("score_parts"),
        s.get("tx_m5_buys"), s.get("tx_m5_sells"),
        s.get("tx_m15_buys"), s.get("tx_m15_sells"),
        s.get("tx_h1_buys"), s.get("tx_h1_sells"),
        s.get("vol_m5_usd"), s.get("vol_m15_usd"), s.get("vol_h1_usd"),
    ))
    conn().commit()
    return cur.lastrowid

def recent_signals(hours_back: int):
    """Get all signals from the last N hours"""
    cutoff = int(time.time()) - hours_back * 3600
    cur = conn().execute(
        "SELECT * FROM signals WHERE ts >= ? ORDER BY ts DESC",
        (cutoff,)
    )
    return cur.fetchall()

def ensure_outcome_row(signal_id: int, horizon: str, t0_price: float):
    """Create an outcome row if it doesn't exist"""
    conn().execute(
        """INSERT OR IGNORE INTO outcomes(signal_id, horizon, t0_price, price_now, ret_pct, updated_ts)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (signal_id, horizon, t0_price, t0_price, 0.0, int(time.time()))
    )
    conn().commit()

def upsert_outcome(signal_id: int, horizon: str, t0_price: float, price_now: float, ret_pct: float):
    """Insert or update an outcome record"""
    conn().execute(
        """INSERT INTO outcomes(signal_id, horizon, t0_price, price_now, ret_pct, updated_ts)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT(signal_id, horizon)
           DO UPDATE SET price_now=excluded.price_now, ret_pct=excluded.ret_pct, updated_ts=excluded.updated_ts""",
        (signal_id, horizon, t0_price, price_now, ret_pct, int(time.time()))
    )
    conn().commit()

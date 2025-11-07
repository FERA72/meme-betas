# core/config.py - Configuration with TEST MODE
import os
from pathlib import Path
from dotenv import load_dotenv, find_dotenv, dotenv_values
from pathlib import Path

# Robustly load .env values preferring file values (override=True)
ENV_SOURCES = []
env_path = find_dotenv(filename=".env", usecwd=True)
if env_path:
    if load_dotenv(env_path, override=True):
        ENV_SOURCES.append(env_path)

# Also try project root alongside this file (../.env)
root_env = (Path(__file__).resolve().parents[1] / ".env")
if root_env.exists():
    if load_dotenv(dotenv_path=root_env, override=True):
        ENV_SOURCES.append(str(root_env))

# If still missing key, read directly from root .env without exporting
if not os.getenv("HELIUS_API_KEY") and root_env.exists():
    vals = dotenv_values(root_env)
    if vals.get("HELIUS_API_KEY"):
        os.environ["HELIUS_API_KEY"] = vals["HELIUS_API_KEY"]
        ENV_SOURCES.append(str(root_env) + " (direct)")


def _env(k, d=None, cast=str):
    """Helper to read environment variables with type casting"""
    v = os.getenv(k, None if d is None else str(d))
    if v is None:
        return d
    if cast is int:
        try:
            return int(v)
        except Exception:
            return int(float(v))
    if cast is float:
        try:
            return float(v)
        except Exception:
            return float(v)
    return v


# ============================================
# TEST MODE - Set to True for easy testing!
# ============================================
TEST_MODE = _env("TEST_MODE", "0") == "1"  # Set TEST_MODE=1 in .env to enable

# --- Required from .env
HELIUS_API_KEY = _env("HELIUS_API_KEY", "")
DISCORD_WEBHOOK = _env("DISCORD_WEBHOOK", "")
DRY_RUN = _env("DRY_RUN", "1") == "1"  # Convert string to boolean

# ============================================
# FILTERS - Easy to modify for testing!
# ============================================

if TEST_MODE:
    # ========== TEST MODE: RELAXED FILTERS ==========
    print("\n🧪 TEST MODE ENABLED - Using relaxed filters!")
    print("   Set TEST_MODE=0 in .env to go back to production\n")
    
    MIN_SCORE = 30              # Was 70 → Now 30 (much easier to qualify)
    MIN_LIQ_USD = 500           # Was 5000 → Now 500 (accept low liquidity)
    MIN_MCAP_USD = 5000         # Was 100000 → Now 5000 (accept small caps)
    MAX_AGE_MIN = 120           # Was 8 → Now 120 (accept coins up to 2 hours old)
    
else:
    # ========== PRODUCTION MODE: STRICT FILTERS ==========
    MIN_SCORE = _env("MIN_SCORE", 70, int)
    MIN_LIQ_USD = _env("MIN_LIQ_USD", 5000, int)
    MIN_MCAP_USD = _env("MIN_MCAP_USD", 100000, int)
    MAX_AGE_MIN = _env("MAX_AGE_MIN", 60, float)  # Changed to 60 minutes (1 hour)


# --- Derived / network
# Support both styles:
# 1) HELIUS_API_KEY=<uuid>
# 2) HELIUS_API_KEY=https://rpc.helius.xyz/?api-key=<uuid>
_key = (HELIUS_API_KEY or "").strip()
if _key.startswith("http://") or _key.startswith("https://"):
    # User put full RPC URL into HELIUS_API_KEY; treat it as HELIUS_RPC
    HELIUS_RPC = _env("HELIUS_RPC", _key)
else:
    HELIUS_RPC = _env("HELIUS_RPC", f"https://rpc.helius.xyz/?api-key={_key}")

RAYDIUM_AMM_V4 = _env(
    "RAYDIUM_AMM_V4", "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8")

# --- Scanning settings (FASTER!)
POLL_SECONDS = _env("POLL_SECONDS", 5, int)  # Changed from 12 to 5 seconds
SCAN_LIMIT = _env("SCAN_LIMIT", 50, int)

# --- Discord / scoring extras
SCORE_REPOST_BUMP = _env("SCORE_REPOST_BUMP", 10, float)

# --- Risk filters
FDV_LIQ_MAX = _env("FDV_LIQ_MAX", 80, float)  # Hard ceiling for FDV/Liq ratio
FDV_GRACE_MIN = _env("FDV_GRACE_MIN", 3.0, float)  # Minutes: skip FDV/Liq check for very fresh pairs

# --- Runner concurrency/TTL
MAX_CONCURRENT_LOOPS = _env("MAX_CONCURRENT_LOOPS", 6, int)
LOOP_TTL_SEC = _env("LOOP_TTL_SEC", 30*60, int)

# --- Fresh-scan behavior
# Skip FDV/Liq ratio check for the first N minutes of a pair's life
FDV_GRACE_MIN = _env("FDV_GRACE_MIN", 3.0, float)
# Maximum allowed FDV/Liq ratio after the grace period
FDV_LIQ_MAX = _env("FDV_LIQ_MAX", 80, float)
# Minutes to suppress re-evaluating the same mint unless it gets posted
MINT_SEEN_TTL_MIN = _env("MINT_SEEN_TTL_MIN", 10, float)
# Require DexScreener pair age to exist (no fallback to tx age); avoids old coins with new trades
REQUIRE_DS_AGE = _env("REQUIRE_DS_AGE", "1") == "1"

# --- Trending scan
TRENDING_ENABLED = _env("TRENDING_ENABLED", "1") == "1"
TRENDING_MAX_AGE_MIN = _env("TRENDING_MAX_AGE_MIN", 120, float)
TRENDING_POLL_SECONDS = _env("TRENDING_POLL_SECONDS", 60, int)

# Skiplists for base/stable assets
def _csv_set(env_key, default_list):
    raw = os.getenv(env_key)
    if not raw:
        return set(default_list)
    return set([x.strip() for x in raw.split(',') if x.strip()])

_DEFAULT_SKIP_BASE_MINTS = [
    "So11111111111111111111111111111111111111112",  # SOL (wrapped)
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
    "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",  # WETH
    "9n4nbM75f5Ui33ZbPYXn59EwSgE8CGsHtAeTH5YFeJ9E",  # WBTC
]
SKIP_BASE_MINTS = _csv_set("SKIP_BASE_MINTS", _DEFAULT_SKIP_BASE_MINTS)
SKIP_SYMBOLS = _csv_set("SKIP_SYMBOLS", ["SOL", "USDC", "USDT", "WBTC", "WETH"])  # extend via env if needed


# ============================================
# Print current configuration on startup
# ============================================
def print_config():
    """Print current filter settings"""
    print("=" * 70)
    print("CURRENT FILTER SETTINGS:")
    print("=" * 70)
    print(f"  MIN_SCORE:     {MIN_SCORE} / 100")
    print(f"  MIN_LIQ_USD:   ${MIN_LIQ_USD:,}")
    print(f"  MIN_MCAP_USD:  ${MIN_MCAP_USD:,}")
    print(f"  MAX_AGE_MIN:   {MAX_AGE_MIN} minutes")
    print(f"  POLL_SECONDS:  {POLL_SECONDS} seconds (scan frequency)")
    print(f"  DRY_RUN:       {DRY_RUN}")
    print(f"  FDV grace:     {FDV_GRACE_MIN} min  |  FDV/Liq max: {FDV_LIQ_MAX}")
    print(f"  Seen TTL:      {MINT_SEEN_TTL_MIN} min  |  Require DS age: {REQUIRE_DS_AGE}")
    print(f"  Skip mints:    {len(SKIP_BASE_MINTS)} base assets | Skip symbols: {', '.join(sorted(list(SKIP_SYMBOLS)))}")
    # Minimal env diagnostics (safe)
    try:
        key_ok = bool(HELIUS_API_KEY)
        key_show = (HELIUS_API_KEY[:6] + '…') if key_ok else '(empty)'
        print(f"  HELIUS_KEY:    {key_show}")
        print(f"  RPC set:       {bool(HELIUS_RPC)}")
        if ENV_SOURCES:
            print(f"  .env sources:  {', '.join(ENV_SOURCES)}")
    except Exception:
        pass
    print("=" * 70)
    print()

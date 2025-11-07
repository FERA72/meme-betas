# core/config.py
# Advanced configuration with regime-aware settings
import os
from dotenv import load_dotenv

load_dotenv()

# === API Keys ===
HELIUS_API_KEY = os.getenv("HELIUS_API_KEY", "").strip()
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "").strip()

if not HELIUS_API_KEY:
    raise SystemExit("ERROR: Set HELIUS_API_KEY in .env")

# === Bot Behavior ===
DRY_RUN = os.getenv("DRY_RUN", "1") == "1"
MAX_AGE_MIN = float(os.getenv("MAX_AGE_MIN", "30"))
MIN_LIQ_USD_BASE = float(os.getenv("MIN_LIQ_USD_BASE", "2500"))
MIN_MCAP_USD = float(os.getenv("MIN_MCAP_USD", "0"))
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "10"))

# === Regime Boundaries (in minutes) ===
FRESH_MAX_AGE = float(os.getenv("FRESH_MAX_AGE", "12"))
YOUNG_MAX_AGE = float(os.getenv("YOUNG_MAX_AGE", "30"))

# === Score Thresholds (regime-specific) ===
MIN_SCORE_FRESH = float(os.getenv("MIN_SCORE_FRESH", "40"))
MIN_SCORE_YOUNG = float(os.getenv("MIN_SCORE_YOUNG", "45"))
SCORE_REPOST_BUMP = float(os.getenv("SCORE_REPOST_BUMP", "8"))

# === Feature Thresholds ===
VOLPULSE_MIN = float(os.getenv("VOLPULSE_MIN", "1.0"))
VOLPULSE_MAX = float(os.getenv("VOLPULSE_MAX", "2.5"))
BUYSELL_RATIO_MIN = float(os.getenv("BUYSELL_RATIO_MIN", "1.2"))
FDV_LIQ_MAX = float(os.getenv("FDV_LIQ_MAX", "300"))

# === Safety Gates ===
SKIP_MINT_AUTHORITY = os.getenv("SKIP_MINT_AUTHORITY", "1") == "1"
SKIP_FREEZE_AUTHORITY = os.getenv("SKIP_FREEZE_AUTHORITY", "1") == "1"
MAX_TOP5_CONCENTRATION = float(os.getenv("MAX_TOP5_CONCENTRATION", "40"))
MAX_DEPLOYER_SELL_PCT = float(os.getenv("MAX_DEPLOYER_SELL_PCT", "1.0"))

# === Rate Limiting ===
MAX_CONCURRENT_REQUESTS = int(os.getenv("MAX_CONCURRENT_REQUESTS", "12"))
BACKOFF_429_SECONDS = int(os.getenv("BACKOFF_429_SECONDS", "30"))

# === Cooldown ===
MINT_REPOST_COOLDOWN = float(os.getenv("MINT_REPOST_COOLDOWN", "8"))

# === API Endpoints ===
HELIUS_RPC = f"https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"
RAYDIUM_AMM_V4 = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"

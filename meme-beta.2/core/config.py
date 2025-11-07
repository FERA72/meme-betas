# core/config.py
# ===============================================================================
# BETA 2.0 CONFIGURATION - PROFESSIONAL GRADE
# This config makes beta.1 look like a toy
# ===============================================================================
import os
from dotenv import load_dotenv

load_dotenv()

# ==================== API KEYS ====================
# REPLACE THESE in your .env file
HELIUS_API_KEY = os.getenv("HELIUS_API_KEY", "REPLACE_ME_WITH_YOUR_HELIUS_API_KEY")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "REPLACE_ME_WITH_YOUR_DISCORD_WEBHOOK")

# ==================== RATE LIMITING ====================
# NEW: Exponential backoff and semaphore-based rate limiting
MAX_CONCURRENT_DEXSCREENER = 12  # Max concurrent API calls
DEXSCREENER_BACKOFF_BASE = 2  # Exponential backoff base (seconds)
MAX_RETRIES = 3  # Max retry attempts

# ==================== CACHING & DEDUPLICATION ====================
# NEW: TTL cache prevents spam
CACHE_TTL_SECONDS = 600  # 10 minutes TTL for (mint, pair) cache
MIN_REPOST_SCORE_DELTA = 8  # Must increase by 8 points to repost
MIN_REPOST_COOLDOWN_SEC = 480  # 8 minutes minimum between reposts

# ==================== AGE THRESHOLDS ====================
FRESH_MAX_AGE = 12  # 0-12 minutes = FRESH regime
YOUNG_MAX_AGE = 30  # 12-30 minutes = YOUNG regime
MAX_AGE_MIN = 30  # Tokens older than this are ignored

# ==================== MINIMUM SCORES ====================
MIN_SCORE_FRESH = 40  # Fresh tokens need 40+ score
MIN_SCORE_YOUNG = 45  # Young tokens need 45+ score (higher bar)

# ==================== WINNER-FINDER MODE ====================
# NEW: Dedicated mode for finding 10x-100x gems
WINNER_MODE_ENABLED = True  # Enable winner candidate detection
WINNER_MIN_LIQ = 2000  # $2k minimum liquidity (allows thin)
WINNER_MAX_AGE = 20  # 20 minutes maximum age
WINNER_MIN_VOLPULSE = 1.5  # Volume must be 1.5x liquidity
WINNER_MIN_FDV_LIQ = 10  # Minimum FDV/Liq ratio
WINNER_MAX_FDV_LIQ = 80  # Maximum FDV/Liq ratio
WINNER_MAX_TOP5_PCT = 45  # Max 45% held by top 5 wallets
WINNER_MIN_BUY_SELL_RATIO = 1.7  # Strong buy pressure required

# ==================== SAFETY GATES ====================
# NEW: Comprehensive safety checks (hard fails)
SAFETY_MIN_LP_LOCKED_PCT = 95  # Require 95% LP locked/burned
SAFETY_MAX_HONEYPOT_TAX = 10  # Max 10% round-trip tax
SAFETY_MAX_DEPLOYER_SELL_PCT = 0.5  # Max 0.5% supply sold by deployer
SAFETY_MAX_TOP5_PCT = 45  # Max 45% held by top 5 (excluding LP)
SAFETY_REQUIRE_MINT_REVOKED = True  # Mint authority must be revoked
SAFETY_REQUIRE_FREEZE_REVOKED = True  # Freeze authority must be revoked

# ==================== LIQUIDITY THRESHOLDS ====================
MIN_LIQ_USD_BASE = 8000  # Base minimum liquidity
# Dynamic thresholds by age:
MIN_LIQ_ULTRA_FRESH = 2500  # < 6 minutes
MIN_LIQ_FRESH = 5000  # 6-12 minutes
MIN_LIQ_YOUNG = 8000  # 12-30 minutes

# ==================== VOLUME REQUIREMENTS ====================
# NEW: Volume pulse metrics
MIN_VOLPULSE_FRESH = 0.8  # 15m volume / liquidity for fresh tokens
MIN_VOLPULSE_YOUNG = 0.5  # Lower requirement for young tokens

# ==================== SCANNING ====================
POLL_SECONDS = 10  # How often to poll for new tokens
RAYDIUM_PROGRAM_ID = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
MAX_SIGNATURES_PER_POLL = 100  # Signatures to fetch per poll

# ==================== ML & ANALYTICS ====================
# NEW: ML-ready infrastructure
ENABLE_ML_LOGGING = True  # Log features as JSON for ML training
ML_LOG_FILE = "ml_features.jsonl"  # JSONL file for ML features
ENABLE_OUTCOME_TRACKING = True  # Track outcomes for backtesting
OUTCOME_HORIZONS = [5, 15, 60, 240, 1440]  # Minutes: 5m, 15m, 1h, 4h, 24h

# ==================== DISCORD ====================
DRY_RUN = False  # Set to True to skip Discord posting
DISCORD_COLOR_FRESH = 0x00FF00  # Green for fresh tokens
DISCORD_COLOR_YOUNG = 0xFFAA00  # Orange for young tokens
DISCORD_COLOR_WINNER = 0xFF00FF  # Magenta for winner candidates

# ==================== MARKET REGIME ====================
# NEW: Dynamic threshold adjustment based on market conditions
ENABLE_REGIME_DETECTION = True  # Auto-adjust thresholds
REGIME_LOOKBACK_HOURS = 24  # Hours to look back for regime detection
REGIME_HOT_THRESHOLD = 0.6  # 60%+ hit rate = hot market
REGIME_COLD_THRESHOLD = 0.3  # <30% hit rate = cold market
REGIME_HOT_SCORE_DELTA = -5  # Lower score requirements in hot market
REGIME_COLD_SCORE_DELTA = +8  # Raise score requirements in cold market

# ==================== DATABASE ====================
DB_PATH = "memebot_beta2.sqlite3"  # Database path

# ==================== LOGGING ====================
LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR
LOG_TO_FILE = True  # Write logs to file
LOG_FILE = "memebot_beta2.log"

# ==================== ENDPOINTS ====================
HELIUS_RPC = f"https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"
DEXSCREENER_BASE = "https://api.dexscreener.com/latest/dex"

# ==================== VALIDATION ====================
def validate_config():
    """Validate configuration on startup"""
    errors = []
    
    if HELIUS_API_KEY == "REPLACE_ME_WITH_YOUR_HELIUS_API_KEY":
        errors.append("❌ HELIUS_API_KEY not set! Update your .env file")
    
    if DISCORD_WEBHOOK_URL == "REPLACE_ME_WITH_YOUR_DISCORD_WEBHOOK":
        errors.append("⚠️  DISCORD_WEBHOOK_URL not set (will skip posting)")
    
    if MIN_SCORE_FRESH >= 100 or MIN_SCORE_YOUNG >= 100:
        errors.append("❌ Score thresholds must be < 100")
    
    if CACHE_TTL_SECONDS < MIN_REPOST_COOLDOWN_SEC:
        errors.append("❌ CACHE_TTL_SECONDS must be >= MIN_REPOST_COOLDOWN_SEC")
    
    return errors

# Run validation on import
_validation_errors = validate_config()
if _validation_errors:
    print("\n⚠️  CONFIGURATION ERRORS:")
    for error in _validation_errors:
        print(f"  {error}")
    print()

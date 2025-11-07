# scanner/config.py
# Scanner Configuration for Beta.3.1
# Adapted from Beta.2 to work with Beta.3.1's PostgreSQL database
import os
from dotenv import load_dotenv

load_dotenv()

# ==================== API KEYS ====================
HELIUS_API_KEY = os.getenv("HELIUS_API_KEY", "")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")
BIRDEYE_API_KEY = os.getenv("BIRDEYE_API_KEY", "")

# ==================== RATE LIMITING ====================
MAX_CONCURRENT_DEXSCREENER = 12
DEXSCREENER_BACKOFF_BASE = 2
MAX_RETRIES = 3

# ==================== CACHING & DEDUPLICATION ====================
CACHE_TTL_SECONDS = 600  # 10 minutes
MIN_REPOST_SCORE_DELTA = 8
MIN_REPOST_COOLDOWN_SEC = 480  # 8 minutes

# ==================== AGE THRESHOLDS ====================
FRESH_MAX_AGE = 12  # 0-12 minutes = FRESH
YOUNG_MAX_AGE = 30  # 12-30 minutes = YOUNG
MAX_AGE_MIN = 30  # Tokens older than this are ignored

# ==================== MINIMUM SCORES ====================
MIN_SCORE_FRESH = 40
MIN_SCORE_YOUNG = 45

# ==================== WINNER-FINDER MODE ====================
WINNER_MODE_ENABLED = True
WINNER_MIN_LIQ = 2000
WINNER_MAX_AGE = 20
WINNER_MIN_VOLPULSE = 1.5
WINNER_MIN_FDV_LIQ = 10
WINNER_MAX_FDV_LIQ = 80
WINNER_MAX_TOP5_PCT = 45
WINNER_MIN_BUY_SELL_RATIO = 1.7

# ==================== SAFETY GATES ====================
SAFETY_MIN_LP_LOCKED_PCT = 95
SAFETY_MAX_HONEYPOT_TAX = 10
SAFETY_MAX_DEPLOYER_SELL_PCT = 0.5
SAFETY_MAX_TOP5_PCT = 45
SAFETY_REQUIRE_MINT_REVOKED = True
SAFETY_REQUIRE_FREEZE_REVOKED = True

# ==================== LIQUIDITY THRESHOLDS ====================
MIN_LIQ_USD_BASE = 8000
MIN_LIQ_ULTRA_FRESH = 2500  # < 6 minutes
MIN_LIQ_FRESH = 5000  # 6-12 minutes
MIN_LIQ_YOUNG = 8000  # 12-30 minutes

# ==================== VOLUME REQUIREMENTS ====================
MIN_VOLPULSE_FRESH = 0.8
MIN_VOLPULSE_YOUNG = 0.5

# ==================== SCANNING ====================
POLL_SECONDS = 10
RAYDIUM_PROGRAM_ID = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
EXTRA_PROGRAM_IDS = [
    pid.strip() for pid in os.getenv("ADDITIONAL_PROGRAM_IDS", "").split(",")
    if pid.strip()
]
DEFAULT_PUMP_FUN_PROGRAMS = [
    "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
]
PUMP_FUN_PROGRAM_IDS = [
    pid.strip()
    for pid in os.getenv(
        "PUMP_FUN_PROGRAM_IDS",
        ",".join(DEFAULT_PUMP_FUN_PROGRAMS),
    ).split(",")
    if pid.strip()
]
SCAN_PROGRAM_IDS = list(
    dict.fromkeys([*PUMP_FUN_PROGRAM_IDS, RAYDIUM_PROGRAM_ID, *EXTRA_PROGRAM_IDS])
)
MAX_SIGNATURES_PER_POLL = 100

# ==================== DISCORD ====================
DRY_RUN = False
DISCORD_COLOR_FRESH = 0x00FF00
DISCORD_COLOR_YOUNG = 0xFFAA00
DISCORD_COLOR_WINNER = 0xFF00FF

# ==================== ENDPOINTS ====================
HELIUS_RPC = f"https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"
HELIUS_ENDPOINT = HELIUS_RPC
DEXSCREENER_BASE = "https://api.dexscreener.com/latest/dex"

# ==================== DEX SELECTION ====================
ALLOWED_DEX_IDS = [
    "raydium",
    "raydium-clmm",
    "orca",
    "orca-whirlpools",
    "meteora",
    "meteora-dlmm",
    "lifinity",
    "aldrin",
    "fluxbeam",
    "pump"
]
PRIMARY_PAIR_SELECTOR = "liq_usd"  # Options: liq_usd, vol_24h, fdv_to_liq
PRIMARY_MIN_LIQ_USD = 100
SOL_MINT_ADDRESS = "So11111111111111111111111111111111111111112"
POOL_SAFE_DOMINANCE_PCT = 55
POOL_OTHER_LIQ_SAFE_USD = 75000

# ==================== DEXSCREENER DISCOVER ====================
DISCOVER_ENABLED = os.getenv("DISCOVER_ENABLED", "true").lower() == "true"
DISCOVER_LIMIT = int(os.getenv("DISCOVER_LIMIT", "40"))
DISCOVER_CHAIN = os.getenv("DISCOVER_CHAIN", "solana")
DISCOVER_MAX_AGE_MIN = int(os.getenv("DISCOVER_MAX_AGE_MIN", str(MAX_AGE_MIN)))
MAX_TOKENS_PER_PROGRAM = int(os.getenv("MAX_TOKENS_PER_PROGRAM", "5"))
PUMP_FUN_TOKENS_PER_PROGRAM = int(os.getenv("PUMP_FUN_TOKENS_PER_PROGRAM", "10"))
NON_PUMP_FUN_TOKENS_PER_PROGRAM = int(
    os.getenv("NON_PUMP_FUN_TOKENS_PER_PROGRAM", str(MAX_TOKENS_PER_PROGRAM))
)
# ==================== LOGGING ====================
LOG_LEVEL = "INFO"


class ScannerConfig:
    """Configuration class for scanner"""
    
    def __init__(self):
        self.HELIUS_API_KEY = HELIUS_API_KEY
        self.DISCORD_WEBHOOK_URL = DISCORD_WEBHOOK_URL
        self.MAX_CONCURRENT_DEXSCREENER = MAX_CONCURRENT_DEXSCREENER
        self.CACHE_TTL_SECONDS = CACHE_TTL_SECONDS
        self.MIN_SCORE_FRESH = MIN_SCORE_FRESH
        self.MIN_SCORE_YOUNG = MIN_SCORE_YOUNG
        self.POLL_SECONDS = POLL_SECONDS
        self.MAX_AGE_MIN = MAX_AGE_MIN
    
    def validate(self):
        """Validate configuration"""
        errors = []
        
        if not HELIUS_API_KEY:
            errors.append("❌ HELIUS_API_KEY not set in .env")
        
        if not DISCORD_WEBHOOK_URL:
            errors.append("⚠️  DISCORD_WEBHOOK_URL not set (will skip posting)")
        
        return errors

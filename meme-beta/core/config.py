# core/config.py
# Configuration module - loads all settings from .env file
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# === API Keys (REPLACE in .env file) ===
HELIUS_API_KEY = os.getenv("HELIUS_API_KEY", "").strip()
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "").strip()

# Check that required keys are present
if not HELIUS_API_KEY or HELIUS_API_KEY == "REPLACE_ME_WITH_YOUR_HELIUS_KEY":
    raise SystemExit("ERROR: Set HELIUS_API_KEY in .env file with your real Helius API key")

# === Bot Behavior Settings ===
MAX_AGE_MIN = int(os.getenv("MAX_AGE_MIN", "5"))          # Max age in minutes for fresh coins
MIN_LIQ_USD = float(os.getenv("MIN_LIQ_USD", "15000"))    # Minimum liquidity in USD
MIN_MCAP_USD = float(os.getenv("MIN_MCAP_USD", "100000")) # Minimum market cap in USD
DRY_RUN = os.getenv("DRY_RUN", "1") == "1"                # If True, prints embeds instead of posting
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "20"))      # How often to poll Helius

# === Score Settings ===
MIN_SCORE = float(os.getenv("MIN_SCORE", "50"))                    # Minimum score to post
SCORE_REPOST_BUMP = float(os.getenv("SCORE_REPOST_BUMP", "10"))   # Score must increase by this much to repost

# === Fresh Coin Grace Settings ===
# Lower thresholds for very fresh coins (so we don't miss new launches)
FRESH_GRACE_MIN = float(os.getenv("FRESH_GRACE_MIN", "2"))        # Under 2 min = use easier gates
FRESH_LIQ_FACTOR = float(os.getenv("FRESH_LIQ_FACTOR", "0.6"))    # 60% of min liq for fresh
SUPER_FRESH_MIN = float(os.getenv("SUPER_FRESH_MIN", "1"))        # Under 1 min = even easier
SUPER_FRESH_FACTOR = float(os.getenv("SUPER_FRESH_FACTOR", "0.4"))# 40% of min liq for super fresh

# === API Endpoints ===
HELIUS_RPC = f"https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"
RAYDIUM_AMM_V4 = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"  # Raydium program address

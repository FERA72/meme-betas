# quick_disable_ai.py
"""
FASTEST FIX - Disable AI in 1 second

Your AI model is rejecting all trades.
This script disables it so your bot uses simple rules that actually trade.

Just run: python quick_disable_ai.py
"""

from pathlib import Path

# Rename models folder so bot can't find AI model
models = Path("./models")
backup = Path("./models_BACKUP")

if models.exists() and not backup.exists():
    models.rename(backup)  # Rename models → models_BACKUP
    print("✅ AI DISABLED!")
    print("   Your bot will now use simple rules:")
    print("   - Score >= 25 + Liquidity >= $800 = BUY")
    print("\n🚀 Run your bot: python run_live.py")
    print("   It will now make trades!")
elif backup.exists():
    print("⚠️  AI already disabled (models_BACKUP exists)")
    print("   Just run: python run_live.py")
else:
    print("❌ No models folder found")
    print("   AI is probably already disabled")
    print("   Just run: python run_live.py")

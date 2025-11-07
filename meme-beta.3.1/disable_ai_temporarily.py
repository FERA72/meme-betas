# disable_ai_temporarily.py
"""
TEMPORARILY DISABLE AI - USE FALLBACK RULES

Why? Your AI learned from old data where tokens lost money.
It's too pessimistic and rejects everything.

This script:
1. Renames models folder (disables AI)
2. Bot uses simple fallback rules (WILL trade!)
3. Collects fresh trading data
4. After 1-2 days, retrain AI on fresh data

SAFE: Original AI backed up, can re-enable anytime
"""

import shutil
from pathlib import Path

models_dir = Path("models")
backup_dir = Path("models_DISABLED_TEMP")

print("\n" + "=" * 70)
print("🔧 TEMPORARILY DISABLE AI")
print("=" * 70)

if not models_dir.exists():
    print("\n⚠️  AI already disabled (no models folder)")
    print("   Bot will use fallback rules")
    
elif backup_dir.exists():
    print("\n⚠️  AI already disabled (models_DISABLED_TEMP exists)")
    print("   Delete models_DISABLED_TEMP to re-enable")
    
else:
    print("\n📦 Backing up AI model...")
    shutil.move(str(models_dir), str(backup_dir))
    
    print("\n✅ AI TEMPORARILY DISABLED!")
    print("\n📋 What happens now:")
    print("   ✅ Bot uses fallback rules (simple score-based)")
    print("   ✅ Will actually trade (not reject everything)")
    print("   ✅ Collects fresh trading data")
    print("   ✅ After 1-2 days, retrain AI on fresh data")
    
    print("\n🎯 Fallback Rules:")
    print("   Score >= 60 = BUY (high confidence)")
    print("   Score >= 45 + Liq >= $1,800 = BUY")
    print("   Score >= 35 + Liq >= $1,200 = BUY")
    print("   Score >= 28 + Liq >= $900 = BUY")
    print("   Even Score >= 22 + Liq >= $700 = BUY!")
    
    print("\n📊 Expected:")
    print("   Will make 5-15 trades per hour")
    print("   Much more aggressive than AI")
    
    print("\n🔄 To re-enable AI later:")
    print("   1. Retrain: python cli.py train --days 7")
    print("   2. Restore: ren models_DISABLED_TEMP models")
    print("   3. Restart bot")

print("\n" + "=" * 70)

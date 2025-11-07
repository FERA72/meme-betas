# toggle_scoring.py
"""
SCORING SYSTEM TOGGLE - EASY SWITCH BETWEEN V1 AND V2

This script lets you safely switch between:
- V1 (Original): Conservative scoring, max 45-55 points
- V2 (Improved): Generous scoring, can reach 70-85 points

HOW IT WORKS:
-------------
The scanner imports from "scanner/scoring.py"
We rename files to change which version is active:

V1 Active:
  scoring.py = V1 (original)
  scoring_v1_backup.py = backup
  scoring_v2.py = V2 (available)

V2 Active:
  scoring.py = V2 (improved)
  scoring_v1_backup.py = V1 (original saved)
  scoring_v2.py = backup

SAFE:
-----
- Original file always backed up
- Can switch back instantly
- No data loss
"""

import shutil
from pathlib import Path

# File paths
SCANNER_DIR = Path("scanner")
CURRENT_SCORING = SCANNER_DIR / "scoring.py"
V1_BACKUP = SCANNER_DIR / "scoring_v1_backup.py"
V2_FILE = SCANNER_DIR / "scoring_v2.py"


def check_current_version():
    """Check which scoring version is currently active"""
    if not CURRENT_SCORING.exists():
        return "NONE"
    
    # Read first few lines to check version
    with open(CURRENT_SCORING, 'r', encoding='utf-8') as f:
        content = f.read(500)  # Read first 500 chars
    
    if "IMPROVED SCORING SYSTEM V2" in content:
        return "V2"
    else:
        return "V1"


def enable_v1():
    """Enable V1 (Original) scoring"""
    print("\n🔄 Switching to V1 (Original) Scoring...")
    
    # Check if V1 backup exists
    if not V1_BACKUP.exists():
        print("❌ ERROR: V1 backup not found!")
        print("   The original scoring file is missing.")
        print("   V2 will remain active.")
        return False
    
    # Backup current if it's V2
    current_ver = check_current_version()
    if current_ver == "V2":
        print("   Backing up V2...")
        shutil.copy2(CURRENT_SCORING, V2_FILE)
    
    # Restore V1 from backup
    print("   Restoring V1 (Original)...")
    shutil.copy2(V1_BACKUP, CURRENT_SCORING)
    
    print("\n✅ V1 (Original) Scoring ENABLED!")
    print("   Scores will be conservative (max 45-55)")
    print("   Restart bot: python run_live.py")
    return True


def enable_v2():
    """Enable V2 (Improved) scoring"""
    print("\n🔄 Switching to V2 (Improved) Scoring...")
    
    # Check if V2 exists
    if not V2_FILE.exists():
        print("❌ ERROR: V2 scoring file not found!")
        print("   File should be at: scanner/scoring_v2.py")
        return False
    
    # Backup V1 if not already backed up
    if not V1_BACKUP.exists():
        print("   Backing up V1 (Original)...")
        shutil.copy2(CURRENT_SCORING, V1_BACKUP)
    
    # Copy V2 to active position
    print("   Activating V2 (Improved)...")
    shutil.copy2(V2_FILE, CURRENT_SCORING)
    
    print("\n✅ V2 (Improved) Scoring ENABLED!")
    print("   Scores will be generous (can reach 70-85)")
    print("   Low market cap tokens get bonus points")
    print("   Restart bot: python run_live.py")
    return True


def show_comparison():
    """Show comparison between V1 and V2"""
    print("\n" + "=" * 70)
    print("📊 SCORING COMPARISON: V1 vs V2")
    print("=" * 70)
    
    print("\n🔴 V1 (ORIGINAL) - Conservative")
    print("   Max realistic score: 45-55")
    print("   Harsh penalties: -30 for mint/freeze active")
    print("   Strict liquidity scaling")
    print("   No market cap bonus")
    print("   ⚠️  Issue: Good tokens get mediocre scores")
    
    print("\n🟢 V2 (IMPROVED) - Generous")
    print("   Max realistic score: 70-85")
    print("   Reduced penalties: -25 for mint/freeze active")
    print("   Better liquidity scaling")
    print("   +5 points bonus for low market cap (<$500k)")
    print("   ✅ Benefit: Good tokens get high scores!")
    
    print("\n📈 EXAMPLE SCORES:")
    print("\n   Token A (Good quality):")
    print("     Volume pulse: 2.2, Liquidity: $3,500")
    print("     V1: 48 points (marginal)")
    print("     V2: 72 points (excellent) 🚀")
    
    print("\n   Token B (High volume):")
    print("     Volume pulse: 3.5, Liquidity: $12,000")
    print("     V1: 52 points (acceptable)")
    print("     V2: 81 points (exceptional) 🚀")
    
    print("\n   Token C (With penalties):")
    print("     Volume pulse: 1.5, Top5: 75%")
    print("     V1: 32 points (weak)")
    print("     V2: 51 points (good) 🚀")
    
    print("\n" + "=" * 70)


def main():
    """Main menu"""
    print("\n" + "=" * 70)
    print("🎚️  SCORING SYSTEM TOGGLE")
    print("=" * 70)
    
    # Check current version
    current = check_current_version()
    
    if current == "V1":
        print(f"\n📍 CURRENT: V1 (Original) - Conservative scoring")
        print("   Tokens max out at 45-55 points")
    elif current == "V2":
        print(f"\n📍 CURRENT: V2 (Improved) - Generous scoring")
        print("   Tokens can reach 70-85 points")
    else:
        print(f"\n⚠️  CURRENT: Unknown")
        print("   scoring.py file missing or corrupted")
    
    print("\n" + "=" * 70)
    print("OPTIONS:")
    print("=" * 70)
    print()
    print("  1️⃣  Enable V1 (Original) - Conservative scoring")
    print("      Use if V2 breaks AI or scores too high")
    print()
    print("  2️⃣  Enable V2 (Improved) - Generous scoring ⭐")
    print("      Recommended! Good tokens get 70-85 points")
    print()
    print("  3️⃣  Show detailed comparison")
    print()
    print("  ❌  Cancel (no changes)")
    print()
    
    choice = input("Choose an option (1/2/3/cancel): ").strip()
    
    if choice == '1':
        success = enable_v1()
        if success:
            print("\n💡 TIP: If AI stops working with V1, you may need to")
            print("        retrain the model on V1 scores:")
            print("        python cli.py train --days 7")
    
    elif choice == '2':
        success = enable_v2()
        if success:
            print("\n💡 TIP: Your AI should work fine with V2!")
            print("        Just restart: python run_live.py")
            print("\n        If AI seems off, retrain:")
            print("        python cli.py train --days 7")
    
    elif choice == '3':
        show_comparison()
        print("\nRun script again to enable V1 or V2")
    
    else:
        print("\n❌ Cancelled - no changes made")
    
    print("\n" + "=" * 70)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

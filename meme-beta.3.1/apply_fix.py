# apply_fix.py
"""
AUTOMATIC FIX APPLIER FOR BETA 3.1

This script automatically fixes the bug in engine.py
It's safe - it makes a backup first!

Just run: python apply_fix.py
"""

import shutil  # Library for copying files
from pathlib import Path  # For working with file paths

# =============================================================================
# CONFIGURATION - YOU DON'T NEED TO CHANGE ANYTHING
# =============================================================================

# File to fix
ENGINE_FILE = Path("live_trader/engine.py")
BACKUP_FILE = Path("live_trader/engine_BACKUP.py")

# The line to find and replace
OLD_LINE = "                self.startup_time,"
NEW_LINE = "                lookback_time,"

# =============================================================================
# MAIN FIX SCRIPT
# =============================================================================

def main():
    """Main function - applies the fix"""
    
    print("\n" + "=" * 70)
    print("🔧 BETA 3.1 FIX APPLIER")
    print("=" * 70)
    
    # Step 1: Check if file exists
    print("\n📁 Step 1: Checking if engine.py exists...")
    if not ENGINE_FILE.exists():
        print(f"❌ ERROR: File not found: {ENGINE_FILE}")
        print("   Make sure you're running this from the project root directory!")
        return
    print(f"✅ Found: {ENGINE_FILE}")
    
    # Step 2: Create backup
    print("\n💾 Step 2: Creating backup...")
    if BACKUP_FILE.exists():
        print(f"⚠️  Backup already exists: {BACKUP_FILE}")
        response = input("   Do you want to overwrite it? (y/n): ")
        if response.lower() != 'y':
            print("   Skipping backup...")
        else:
            shutil.copy2(ENGINE_FILE, BACKUP_FILE)
            print(f"✅ Backup created: {BACKUP_FILE}")
    else:
        shutil.copy2(ENGINE_FILE, BACKUP_FILE)
        print(f"✅ Backup created: {BACKUP_FILE}")
    
    # Step 3: Read current file
    print("\n📖 Step 3: Reading current file...")
    with open(ENGINE_FILE, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Step 4: Check if already fixed
    print("\n🔍 Step 4: Checking if already fixed...")
    if OLD_LINE not in content:
        if NEW_LINE in content:
            print("✅ File is already fixed! No changes needed.")
            return
        else:
            print("⚠️  WARNING: Could not find the line to replace!")
            print("   The file might have been modified already.")
            print("   Original line expected:")
            print(f"   '{OLD_LINE}'")
            return
    
    # Step 5: Apply fix
    print("\n✏️  Step 5: Applying fix...")
    fixed_content = content.replace(OLD_LINE, NEW_LINE)
    
    # Step 6: Write fixed file
    print("\n💾 Step 6: Writing fixed file...")
    with open(ENGINE_FILE, 'w', encoding='utf-8') as f:
        f.write(fixed_content)
    print(f"✅ Fixed file written: {ENGINE_FILE}")
    
    # Step 7: Verify fix
    print("\n🔍 Step 7: Verifying fix...")
    with open(ENGINE_FILE, 'r', encoding='utf-8') as f:
        verify_content = f.read()
    
    if NEW_LINE in verify_content and OLD_LINE not in verify_content:
        print("✅ Fix verified successfully!")
        print("\n" + "=" * 70)
        print("🎉 FIX APPLIED SUCCESSFULLY!")
        print("=" * 70)
        print("\nWhat changed:")
        print(f"  ❌ OLD: {OLD_LINE.strip()}")
        print(f"  ✅ NEW: {NEW_LINE.strip()}")
        print("\nWhat this does:")
        print("  The bot now looks back 30 minutes for tokens,")
        print("  instead of only looking at tokens scanned after it started.")
        print("\nNext steps:")
        print("  1. Run your bot: python run_live.py")
        print("  2. You should now see tokens being evaluated!")
        print("\nIf something goes wrong:")
        print(f"  Your backup is saved at: {BACKUP_FILE}")
        print("=" * 70 + "\n")
    else:
        print("❌ ERROR: Fix verification failed!")
        print("   Restoring from backup...")
        shutil.copy2(BACKUP_FILE, ENGINE_FILE)
        print("✅ Backup restored")


# =============================================================================
# RUN THE SCRIPT
# =============================================================================

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # If anything goes wrong, show the error
        print(f"\n❌ ERROR: {e}")
        print("\nFull error details:")
        import traceback
        traceback.print_exc()
        print("\n💡 TIP: Make sure you're in the project directory!")

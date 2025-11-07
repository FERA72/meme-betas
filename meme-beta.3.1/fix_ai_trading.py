# fix_ai_trading.py
"""
FIX AI TRADING - Make Your Bot Actually Trade!

Your AI model is too conservative (95 SELL signals, 0 BUY signals).
This script gives you 2 options to fix it.
"""

import os
from pathlib import Path

def option1_disable_ai():
    """
    Option 1: Disable AI, use simple rules
    
    This renames the models folder so the bot can't find the AI model.
    It will fall back to simple score-based rules that actually trade.
    """
    print("\n" + "=" * 70)
    print("OPTION 1: DISABLE AI MODE")
    print("=" * 70)
    
    models_dir = Path("./models")
    backup_dir = Path("./models_BACKUP")
    
    if not models_dir.exists():
        print("❌ No models folder found")
        return False
    
    if backup_dir.exists():
        print("⚠️  Backup already exists at models_BACKUP")
        print("   Delete it first if you want to try again")
        return False
    
    # Rename models folder so bot can't find it
    models_dir.rename(backup_dir)
    
    print("\n✅ AI model disabled!")
    print("   - Renamed: models → models_BACKUP")
    print("   - Bot will now use simple rules:")
    print("     • Score >= 25 AND Liquidity >= $800 = BUY")
    print("     • Score >= 50 = BUY (high confidence)")
    print("\n🎯 This will make your bot trade!")
    return True


def option2_lower_confidence():
    """
    Option 2: Lower AI confidence threshold
    
    Makes the AI less picky by lowering the confidence threshold.
    """
    print("\n" + "=" * 70)
    print("OPTION 2: LOWER AI CONFIDENCE THRESHOLD")
    print("=" * 70)
    
    env_file = Path(".env")
    
    if not env_file.exists():
        print("❌ .env file not found")
        return False
    
    # Read current .env
    with open(env_file, 'r') as f:
        lines = f.readlines()
    
    # Check if AI_MIN_CONFIDENCE already exists
    has_confidence = any('AI_MIN_CONFIDENCE' in line for line in lines)
    
    if has_confidence:
        print("⚠️  AI_MIN_CONFIDENCE already exists in .env")
        print("   Updating it to 0.30 (very low threshold)...")
        
        # Update existing line
        new_lines = []
        for line in lines:
            if 'AI_MIN_CONFIDENCE' in line and not line.strip().startswith('#'):
                new_lines.append('AI_MIN_CONFIDENCE=0.30  # LOWERED - AI will trade more\n')
            else:
                new_lines.append(line)
        lines = new_lines
    else:
        print("✅ Adding AI_MIN_CONFIDENCE to .env...")
        
        # Find AI section or add at end
        ai_section_found = False
        for i, line in enumerate(lines):
            if '# AI CONFIGURATION' in line or '# TRADING PARAMETERS' in line:
                # Insert after this section header
                lines.insert(i + 1, 'AI_MIN_CONFIDENCE=0.30  # Very low threshold - AI will trade more\n')
                ai_section_found = True
                break
        
        if not ai_section_found:
            # Add at end
            lines.append('\n# ============================================\n')
            lines.append('# AI CONFIGURATION\n')
            lines.append('# ============================================\n')
            lines.append('AI_MIN_CONFIDENCE=0.30  # Very low threshold - AI will trade more\n')
    
    # Write updated .env
    with open(env_file, 'w') as f:
        f.writelines(lines)
    
    print("\n✅ AI confidence threshold lowered to 30%!")
    print("   - Before: 55% (default) - very picky")
    print("   - After: 30% - will trade more")
    print("\n🎯 AI will now accept more trades!")
    return True


def option3_delete_model():
    """
    Option 3: Delete the AI model completely
    
    This permanently removes the model so the bot always uses simple rules.
    """
    print("\n" + "=" * 70)
    print("OPTION 3: DELETE AI MODEL (Permanent)")
    print("=" * 70)
    
    models_dir = Path("./models")
    
    if not models_dir.exists():
        print("❌ No models folder found")
        return False
    
    print("⚠️  WARNING: This will permanently delete your trained model!")
    response = input("   Are you sure? (yes/no): ")
    
    if response.lower() != 'yes':
        print("   Cancelled")
        return False
    
    # Delete models folder
    import shutil
    shutil.rmtree(models_dir)
    
    print("\n✅ AI model deleted!")
    print("   Bot will now always use simple rules")
    return True


def main():
    """Main menu"""
    print("\n" + "=" * 70)
    print("🔧 FIX AI TRADING - MAKE YOUR BOT TRADE!")
    print("=" * 70)
    
    print("\nPROBLEM:")
    print("  Your AI model evaluated 95 tokens but gave 0 BUY signals.")
    print("  It learned to be TOO CONSERVATIVE and rejects everything!")
    
    print("\nSOLUTIONS:")
    print()
    print("  1️⃣  DISABLE AI (Use simple rules) - RECOMMENDED ⭐")
    print("      Bot will use: Score >= 25 + Liquidity >= $800 = BUY")
    print("      This WILL make your bot trade!")
    print()
    print("  2️⃣  LOWER AI CONFIDENCE (Keep AI but less picky)")
    print("      Bot will accept trades with only 30% confidence")
    print("      Might make 1-5 trades per hour")
    print()
    print("  3️⃣  DELETE MODEL (Permanent, always use simple rules)")
    print("      Same as option 1 but can't undo")
    print()
    print("  ❌  CANCEL (No changes)")
    print()
    
    choice = input("Choose an option (1/2/3/cancel): ").strip()
    
    if choice == '1':
        success = option1_disable_ai()
    elif choice == '2':
        success = option2_lower_confidence()
    elif choice == '3':
        success = option3_delete_model()
    else:
        print("\n❌ Cancelled - no changes made")
        return
    
    if success:
        print("\n" + "=" * 70)
        print("✅ FIX APPLIED!")
        print("=" * 70)
        print("\nNEXT STEPS:")
        print("  1. Run your bot: python run_live.py")
        print("  2. You should now see trades being made!")
        print("  3. Watch for messages like:")
        print("     '✅ ENTERING: PEPE (Good score 42.0)'")
        print()
        print("TO UNDO:")
        if choice == '1':
            print("  - Rename: models_BACKUP → models")
        elif choice == '2':
            print("  - Edit .env: Change AI_MIN_CONFIDENCE back to 0.55")
        elif choice == '3':
            print("  - Retrain model: python cli.py train --days 7")
        print()
        print("=" * 70)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

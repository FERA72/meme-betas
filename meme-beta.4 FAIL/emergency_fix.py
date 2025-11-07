# emergency_fix.py
"""
EMERGENCY FIX: Make bot enter tokens immediately (for testing)

This temporarily disables most filters so you can see the bot working.
WARNING: This will enter MANY bad tokens! Only use for testing!
"""

import sys
from pathlib import Path

def apply_emergency_fix():
    """Apply emergency fix to make bot start entering"""
    
    print("=" * 80)
    print("⚠️  APPLYING EMERGENCY FIX")
    print("=" * 80)
    print()
    print("This will TEMPORARILY make the bot very aggressive.")
    print("It will enter almost any token it finds.")
    print()
    print("Use this ONLY to test if the system is working!")
    print()
    input("Press ENTER to continue or Ctrl+C to cancel...")
    print()
    
    # Fix 1: Relax scanner filters
    scanner_file = Path(__file__).parent / "scanner" / "active_scanner.py"
    
    with open(scanner_file, 'r') as f:
        content = f.read()
    
    # Replace strict filters with relaxed ones
    content = content.replace(
        "self.min_liquidity_usd = 5000",
        "self.min_liquidity_usd = 1000  # EMERGENCY: Was 5000"
    )
    content = content.replace(
        "self.min_volume_24h = 10000",
        "self.min_volume_24h = 2000  # EMERGENCY: Was 10000"
    )
    content = content.replace(
        "self.min_trades_per_minute = 6",
        "self.min_trades_per_minute = 1  # EMERGENCY: Was 6"
    )
    
    with open(scanner_file, 'w') as f:
        f.write(content)
    
    print("✅ Fixed scanner filters (now very relaxed)")
    
    # Fix 2: Relax agent bootstrap rules
    agent_file = Path(__file__).parent / "ml_agent" / "agent.py"
    
    with open(agent_file, 'r') as f:
        content = f.read()
    
    # Replace strict bootstrap with relaxed
    old_bootstrap = """        if source == 'pumpfun':
            # Early entry on Pump.fun tokens
            should_enter = (5 <= progress <= 20 and age_min < 10)
        else:
            # Regular tokens - check liquidity
            should_enter = (
                token.get('liquidity_usd', 0) >= 5000 and
                token.get('volume_1h_usd', 0) >= 500
            )"""
    
    new_bootstrap = """        if source == 'pumpfun':
            # Early entry on Pump.fun tokens - EMERGENCY: Very relaxed
            should_enter = (progress > 0 and age_min < 60)
        else:
            # Regular tokens - EMERGENCY: Very relaxed
            should_enter = (
                token.get('liquidity_usd', 0) >= 1000 and
                token.get('volume_1h_usd', 0) >= 100
            )"""
    
    if old_bootstrap in content:
        content = content.replace(old_bootstrap, new_bootstrap)
        
        with open(agent_file, 'w') as f:
            f.write(content)
        
        print("✅ Fixed agent bootstrap rules (now very relaxed)")
    else:
        print("⚠️  Could not find agent bootstrap code (might be already fixed)")
    
    # Fix 3: Lower PumpFun progress requirement
    env_file = Path(__file__).parent / ".env"
    
    if env_file.exists():
        with open(env_file, 'r') as f:
            lines = f.readlines()
        
        new_lines = []
        found = False
        for line in lines:
            if line.startswith('MIN_PUMPFUN_PROGRESS_TO_WATCH='):
                new_lines.append('MIN_PUMPFUN_PROGRESS_TO_WATCH=1  # EMERGENCY: Was higher\n')
                found = True
            else:
                new_lines.append(line)
        
        if not found:
            new_lines.append('\n# EMERGENCY FIX\nMIN_PUMPFUN_PROGRESS_TO_WATCH=1\n')
        
        with open(env_file, 'w') as f:
            f.writelines(new_lines)
        
        print("✅ Fixed .env PumpFun progress (now 1%)")
    
    print()
    print("=" * 80)
    print("✅ EMERGENCY FIX APPLIED!")
    print("=" * 80)
    print()
    print("Now try running:")
    print("  python complete_runner.py --mode simulate")
    print()
    print("The bot should start entering tokens immediately.")
    print()
    print("⚠️  REMEMBER: This is for TESTING ONLY!")
    print("After confirming the system works, we'll tune it properly.")
    print()

if __name__ == "__main__":
    apply_emergency_fix()

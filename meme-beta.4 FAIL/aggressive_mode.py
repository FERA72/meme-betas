# aggressive_mode.py
"""
AGGRESSIVE TRADING MODE CONFIGURATION

This makes the bot trade MORE AGGRESSIVELY:
- Enters MORE trades
- Exits FASTER (take quick profits)
- Smaller positions (spread risk)
- Higher turnover

USAGE:
    python complete_runner.py --mode simulate --hours 4 --aggressive
"""

# AGGRESSIVE ENTRY SETTINGS
AGGRESSIVE_ENTRY = {
    # Progress range (wider = more tokens)
    'min_progress': 10,      # Was 15, now 10 (earlier entry!)
    'max_progress': 75,      # Was 65, now 75 (later entry!)
    
    # Age limit (longer = more tokens)
    'max_age_min': 30,       # Was 20, now 30 (older tokens OK!)
    
    # Position limits (higher = more trades)
    'max_positions': 5,      # Was 3, now 5 (more concurrent!)
    'min_capital': 1.5,      # Was 2.0, now 1.5 (lower barrier!)
    
    # Position sizing (smaller = more trades)
    'position_pct': 0.20,    # Was 0.30, now 0.20 (20% per trade)
    'max_position': 2.5,     # Was 3.0, now 2.5 (smaller max)
    'min_position': 1.5,     # Was 2.0, now 1.5 (smaller min)
}

# AGGRESSIVE EXIT SETTINGS
AGGRESSIVE_EXIT = {
    # Take profit (lower = exit faster!)
    'take_profit_pct': 25,   # Was 40, now 25 (take profit sooner!)
    
    # Stop loss (tighter = cut losses faster!)
    'stop_loss_pct': -8,     # Was -12, now -8 (tighter stop!)
    
    # Time exits (shorter = don't hold long!)
    'max_hold_min': 15,      # Was 25, now 15 (exit faster!)
    
    # Quick wins (scalp for small profits!)
    'quick_win_pct': 12,     # If +12% after 8 min = exit!
    'quick_win_time': 8,     # Min 8 minutes
    
    # Cut small losses fast
    'cut_loss_pct': -3,      # If -3% after 10 min = cut it!
    'cut_loss_time': 10,     # Min 10 minutes
}

# SPEED SETTINGS
AGGRESSIVE_SPEED = {
    # How often to check for trades
    'decision_interval': 0.5,   # Was 1.0, now 0.5 (check 2x faster!)
    'update_interval': 0.3,     # Was 0.5, now 0.3 (update prices faster!)
    'scan_interval': 5,         # Was 10, now 5 (scan 2x more often!)
}

# EXPLANATION
EXPLANATION = """
🚀 AGGRESSIVE MODE EXPLAINED:

ENTRY (More Trades):
✅ 10-75% progress (was 15-65%) - Wider range
✅ Up to 30 min age (was 20 min) - Older tokens OK
✅ Up to 5 positions (was 3) - More concurrent trades
✅ 20% per position (was 30%) - Smaller positions, more diversification

EXIT (Faster):
✅ Take profit at +25% (was +40%) - Lock in wins faster!
✅ Stop loss at -8% (was -12%) - Cut losses tighter!
✅ Max hold 15 min (was 25 min) - Don't hold bags!
✅ Quick wins: +12% after 8 min - Scalp profits!
✅ Cut losses: -3% after 10 min - Don't let losses grow!

SPEED (Higher Turnover):
✅ Check 2x faster - More responsive
✅ Update prices faster - Stay current
✅ Scan 2x more often - Find more tokens

RESULT:
🎯 10-20 trades per hour (vs 5-10 normal)
🎯 Many small wins (10-30% each)
🎯 Quick exits (5-15 min holds)
🎯 Higher win rate (more small wins, fewer big losses)
"""

def print_settings():
    """Print aggressive mode settings"""
    print("\n" + "=" * 80)
    print("🚀 AGGRESSIVE MODE ENABLED")
    print("=" * 80)
    print()
    print("ENTRY SETTINGS:")
    print(f"   Progress range: {AGGRESSIVE_ENTRY['min_progress']}-{AGGRESSIVE_ENTRY['max_progress']}%")
    print(f"   Max age: {AGGRESSIVE_ENTRY['max_age_min']} minutes")
    print(f"   Max positions: {AGGRESSIVE_ENTRY['max_positions']}")
    print(f"   Position size: {AGGRESSIVE_ENTRY['position_pct']*100:.0f}% of capital")
    print()
    print("EXIT SETTINGS:")
    print(f"   Take profit: +{AGGRESSIVE_EXIT['take_profit_pct']}%")
    print(f"   Stop loss: {AGGRESSIVE_EXIT['stop_loss_pct']}%")
    print(f"   Max hold time: {AGGRESSIVE_EXIT['max_hold_min']} minutes")
    print(f"   Quick win: +{AGGRESSIVE_EXIT['quick_win_pct']}% after {AGGRESSIVE_EXIT['quick_win_time']} min")
    print(f"   Cut loss: {AGGRESSIVE_EXIT['cut_loss_pct']}% after {AGGRESSIVE_EXIT['cut_loss_time']} min")
    print()
    print("💡 STRATEGY:")
    print("   Many small wins >>> Few big wins")
    print("   Quick in, quick out >>> Hold and pray")
    print("   Cut losses fast >>> Let losses run")
    print()
    print("=" * 80)
    print()

if __name__ == "__main__":
    print(EXPLANATION)
    print_settings()

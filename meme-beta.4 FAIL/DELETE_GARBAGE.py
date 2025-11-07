# DELETE_GARBAGE.py
"""
Delete all the unnecessary garbage files
"""

import os
from pathlib import Path

# All the MD files that are useless
garbage_files = [
    "ACTUAL_FIX.md",
    "AI_LEARNING_SYSTEM.md",
    "CHECKLIST.md",
    "COMPLETE_SUMMARY.md",
    "COMPLETION_GUIDE.md",
    "COMPREHENSIVE_ANALYSIS_V2.md",
    "COMPREHENSIVE_FIX_GUIDE.md",
    "CRITICAL_FIXES_APPLIED.md",
    "DATABASE_COMPLETE.md",
    "DATABASE_FIX_GUIDE.md",
    "DATABASE_SETUP.md",
    "EVERYTHING_FIXED.md",
    "FILES_FIXED_README.md",
    "FILE_GUIDE.md",
    "FINAL_SUMMARY.md",
    "FIXED.md",
    "FIXED_FOR_REAL.md",
    "FIXES_APPLIED.md",
    "FIXES_SUMMARY.md",
    "HOW_TO_INTEGRATE_NEW_SCANNER.md",
    "HOW_TO_USE.md",
    "HOW_TO_VIEW_LOGS.md",
    "INDEX.md",
    "INTEGRATION_COMPLETE.md",
    "ML_AGENT_READY.md",
    "NEW_SCANNER_README.md",
    "PUMPFUN_GUIDE.md",
    "PUMPFUN_UPGRADE.md",
    "QUICK_FIX_GUIDE.md",
    "REAL_FIX.md",
    "SCALPING_STRATEGY.md",
    "SCANNER_FIXED.md",
    "START_HERE.md",
    "STEP_BY_STEP_FIX_GUIDE.md",
    "SUMMARY.md",
    "UPGRADE_GUIDE.md",
    # Old runner files
    "runner_FIXED.py",
    "complete_runner.py",
    "simulation_runner.py",
    "run_realtime_pipeline.py",
    "run_with_dashboard.py",
    "test_webhook.py",
    "TEST_SYSTEM.py",
    "FULL_SYSTEM_TEST.py"
]

deleted = []
for f in garbage_files:
    path = Path(f)
    if path.exists():
        try:
            path.unlink()
            deleted.append(f)
            print(f"🗑️  Deleted: {f}")
        except Exception as e:
            print(f"❌ Error deleting {f}: {e}")

print(f"\n✅ Deleted {len(deleted)} garbage files")

@echo off
echo Deleting old garbage files...

del /F /Q "scanner\active_scanner.py" 2>nul
del /F /Q "live_engine\trading_engine_fixed.py" 2>nul
del /F /Q "run_live_scanner.py" 2>nul
del /F /Q "test_active_scanner.py" 2>nul
del /F /Q "SCANNER_FIXED.md" 2>nul
del /F /Q "QUICK_START.md" 2>nul
del /F /Q "ACTUAL_FIX.md" 2>nul
del /F /Q "FIXED_FOR_REAL.md" 2>nul
del /F /Q "SUMMARY.md" 2>nul
del /F /Q "REAL_FIX.md" 2>nul
del /F /Q "HOW_TO_USE.md" 2>nul
del /F /Q "SCALPING_STRATEGY.md" 2>nul

echo Done!
echo.
echo READ: AI_LEARNING_SYSTEM.md
pause

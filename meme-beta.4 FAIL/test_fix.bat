@echo off
REM Quick test of the fixed scanner

echo.
echo ================================================================================
echo   TESTING FIXED SCANNER
echo ================================================================================
echo.
echo This will test if the scanner can find tokens now...
echo.
pause

python TEST_SCANNER_NOW.py

echo.
echo ================================================================================
echo.
echo If you saw tokens above, your scanner is WORKING!
echo.
echo Next step: Run the full system
echo   python complete_runner.py --mode simulate --hours 0.5
echo.
echo Or use start.bat and choose option 1
echo.
pause

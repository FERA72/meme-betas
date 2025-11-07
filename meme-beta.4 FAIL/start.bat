@echo off
REM start.bat - Easy launcher for Beta.4

echo.
echo ================================================
echo   BETA.4 TRADING SYSTEM
echo ================================================
echo.
echo Choose mode:
echo   1. Simulate (collect training data)
echo   2. Live Trading (use trained model)
echo   3. Test system
echo   4. Train model
echo.

set /p choice="Enter choice (1-4): "

if "%choice%"=="1" (
    echo.
    echo Starting SIMULATION mode...
    echo Running continuously until you press Ctrl+C
    echo.
    python complete_runner.py --mode simulate
)

if "%choice%"=="2" (
    echo.
    echo Starting LIVE mode...
    echo Using trained ML model
    echo.
    python complete_runner.py --mode live
)

if "%choice%"=="3" (
    echo.
    echo Testing system components...
    echo.
    python quick_test.py
)

if "%choice%"=="4" (
    echo.
    echo Training ML model...
    echo.
    python training/train_from_db.py --days 7
)

echo.
pause

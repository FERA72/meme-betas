# start.ps1
# Simple startup script for Advanced FreshBot

Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host "   FRESHBOT ADVANCED v2.0 STARTUP" -ForegroundColor Green
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host ""

# Check if venv exists
if (-not (Test-Path ".venv")) {
    Write-Host "   Creating virtual environment..." -ForegroundColor Yellow
    python -m venv .venv
    Write-Host "   Done!" -ForegroundColor Green
    Write-Host ""
}

# Activate venv
Write-Host "   Activating virtual environment..." -ForegroundColor Cyan
& .\.venv\Scripts\Activate.ps1

# Install dependencies
Write-Host "   Checking dependencies..." -ForegroundColor Cyan
pip install -q -r requirements.txt

Write-Host ""
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host ""

# Start bot
Write-Host "   Starting bot..." -ForegroundColor Green
Write-Host ""
python .\runner.py

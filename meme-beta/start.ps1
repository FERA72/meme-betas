# Quick Start Script for FreshBot
# Double-click this file to activate venv and run the bot

Write-Host "=== FreshBot Quick Start ===" -ForegroundColor Cyan
Write-Host ""

# Navigate to script directory
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptPath

# Check if venv exists
if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    Write-Host "Virtual environment not found!" -ForegroundColor Red
    Write-Host "Please run setup first:" -ForegroundColor Yellow
    Write-Host "  python -m venv .venv" -ForegroundColor Yellow
    Write-Host "  .\.venv\Scripts\Activate" -ForegroundColor Yellow
    Write-Host "  pip install -r requirements.txt" -ForegroundColor Yellow
    Write-Host ""
    Read-Host "Press Enter to exit"
    exit
}

# Activate venv
Write-Host "Activating virtual environment..." -ForegroundColor Green
& ".\.venv\Scripts\Activate.ps1"

# Check if .env is configured
$envContent = Get-Content .env -Raw
if ($envContent -match "REPLACE_ME") {
    Write-Host ""
    Write-Host "⚠️  WARNING: .env file not configured!" -ForegroundColor Yellow
    Write-Host "Please edit .env and add your API keys:" -ForegroundColor Yellow
    Write-Host "  - HELIUS_API_KEY" -ForegroundColor Yellow
    Write-Host "  - DISCORD_WEBHOOK" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "See SETUP.md for instructions." -ForegroundColor Cyan
    Write-Host ""
    $continue = Read-Host "Continue anyway? (y/n)"
    if ($continue -ne "y") {
        exit
    }
}

Write-Host ""
Write-Host "Starting FreshBot..." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop" -ForegroundColor Gray
Write-Host ""

# Run the bot
python .\runner.py

Write-Host ""
Write-Host "Bot stopped." -ForegroundColor Yellow
Read-Host "Press Enter to exit"

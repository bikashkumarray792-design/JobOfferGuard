# JobOfferGuard (OfferCheck) - Windows Startup Script
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] Python 3.11+ was not found in PATH. Install Python first." -ForegroundColor Red
    exit 1
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating virtual environment (.venv)..." -ForegroundColor Cyan
    python -m venv .venv
}

$py = ".\.venv\Scripts\python.exe"

Write-Host "Checking dependencies..." -ForegroundColor Cyan
& $py -c "import streamlit, fastapi, uvicorn, requests, pandas, dotenv, pypdf" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing dependencies from requirements.txt..." -ForegroundColor Cyan
    & $py -m pip install -r requirements.txt
}

if (-not (Test-Path ".env")) {
    Write-Host "[WARN] .env file not found. Create it from .env.example:" -ForegroundColor Yellow
    Write-Host "       Copy-Item .env.example .env" -ForegroundColor Yellow
    Write-Host "       Continuing with default mock/fallback behavior..." -ForegroundColor Yellow
}

$mode = if ($args.Count -gt 0) { $args[0] } else { "ui" }
if ($mode -eq "api") {
    Write-Host "Starting JobOfferGuard FastAPI server on http://localhost:8000 ..." -ForegroundColor Green
    & $py -m uvicorn api:app --host 0.0.0.0 --port 8000
} elseif ($mode -eq "eval") {
    Write-Host "Running evaluation..." -ForegroundColor Green
    & $py evaluate.py
} else {
    Write-Host "Starting JobOfferGuard Streamlit UI on http://localhost:8501 ..." -ForegroundColor Green
    & $py -m streamlit run app.py
}

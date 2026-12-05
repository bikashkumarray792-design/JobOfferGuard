#!/usr/bin/env bash
# JobOfferGuard (OfferCheck) - macOS/Linux Startup Script
set -euo pipefail
cd "$(dirname "$0")"

PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
else
    echo "[ERROR] Python 3.11+ not found. Please install Python first."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "Creating virtual environment (.venv)..."
    "$PYTHON_BIN" -m venv .venv
fi

PY=".venv/bin/python"

if ! "$PY" -c "import streamlit, fastapi, uvicorn, requests, pandas, dotenv, pypdf" >/dev/null 2>&1; then
    echo "Installing dependencies from requirements.txt..."
    "$PY" -m pip install -r requirements.txt
fi

if [ ! -f ".env" ]; then
    echo "[WARN] .env file not found. Create it from .env.example:"
    echo "       cp .env.example .env"
    echo "       Continuing with default mock/fallback behavior..."
fi

MODE="${1:-ui}"
case "$MODE" in
    api)
        echo "Starting JobOfferGuard FastAPI server on http://localhost:8000 ..."
        exec "$PY" -m uvicorn api:app --host 0.0.0.0 --port 8000
        ;;
    eval)
        echo "Running evaluation..."
        exec "$PY" evaluate.py
        ;;
    *)
        echo "Starting JobOfferGuard Streamlit UI on http://localhost:8501 ..."
        exec "$PY" -m streamlit run app.py
        ;;
esac

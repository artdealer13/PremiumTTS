#!/bin/bash
# Запуск тестов и приложения MAgNOlia TTS

set -e
cd "$(dirname "$0")"

if [ -d ".venv" ]; then
    VENV=".venv"
elif [ -d "venv" ]; then
    VENV="venv"
elif [ -d "../venv" ]; then
    VENV="../venv"
else
    echo "Create venv first: python3 -m venv .venv && .venv/bin/pip install -r config/requirements.txt"
    exit 1
fi

PY="$VENV/bin/python"
source "$VENV/bin/activate"

echo "MAgNOlia TTS — tests and run"
echo "============================"
echo "Using: $PY"
echo ""
echo "1. Running tests..."
"$PY" -m pytest tests/ -v --tb=short -x
echo ""
echo "2. Starting app at http://127.0.0.1:8084 (Ctrl+C to stop)"
"$PY" run_app.py

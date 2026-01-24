#!/bin/bash
# MAgNOlia TTS — запуск приложения

set -e
cd "$(dirname "$0")"

# Ищем venv: .venv (в проекте) -> venv -> ../venv
if [ -d ".venv" ]; then
    VENV=".venv"
elif [ -d "venv" ]; then
    VENV="venv"
elif [ -d "../venv" ]; then
    VENV="../venv"
else
    echo "Virtual environment not found. Creating .venv..."
    python3 -m venv .venv
    VENV=".venv"
fi

PY="$VENV/bin/python"
PIP="$VENV/bin/pip"

echo "MAgNOlia TTS v2.0.0"
echo "=================="
echo "Activating venv: $VENV"
source "$VENV/bin/activate"

if [ ! -f "app/tts_service.py" ]; then
    echo "Error: run this script from the PremiumTTS directory"
    exit 1
fi

echo "Installing requirements..."
"$PIP" install -q -r config/requirements.txt

if [ -f "../service_account_key.json" ] && [ ! -f "service_account_key.json" ]; then
    cp "../service_account_key.json" ./
fi

echo "Starting at http://127.0.0.1:8084"
echo "Stop with Ctrl+C"
echo ""

(sleep 3 && open "http://127.0.0.1:8084" 2>/dev/null) &
"$PY" run_app.py

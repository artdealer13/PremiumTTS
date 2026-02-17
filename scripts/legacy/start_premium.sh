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

# Загрузка Yandex API Key (если есть)
[ -f "yandex_api_env.sh" ] && source yandex_api_env.sh && echo "✓ Yandex API Key загружен"

if [ ! -f "app/tts_service.py" ]; then
    echo "Error: run this script from the PremiumTTS directory"
    exit 1
fi

echo "Installing requirements..."
"$PIP" install -q -r config/requirements.txt

if [ -f "../service_account_key.json" ] && [ ! -f "service_account_key.json" ]; then
    cp "../service_account_key.json" ./
fi

if [ ! -f "service_account_key.json" ] && [ -z "$YANDEX_API_KEY" ]; then
    echo "Ключ не найден — приложение запустится, синтез недоступен. См. YANDEX_KEY_PROMPT.md или yandex_api_env.example.sh"
fi

# Освободить порт 8084, если занят
if lsof -ti:8084 >/dev/null 2>&1; then
    echo "Освобождаю порт 8084..."
    lsof -ti:8084 | xargs kill -9 2>/dev/null || true
    sleep 1
fi

echo "Starting at http://127.0.0.1:8084"
echo "Stop with Ctrl+C"
echo ""

# Открыть браузер через 3 сек (macOS: open, Linux: xdg-open)
(sleep 3 && (open "http://127.0.0.1:8084" 2>/dev/null || xdg-open "http://127.0.0.1:8084" 2>/dev/null)) &
"$PY" run_app.py

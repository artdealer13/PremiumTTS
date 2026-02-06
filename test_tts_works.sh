#!/bin/bash
# Автоматический тест TTS: диагностика + проверка синтеза
# Запуск: ./test_tts_works.sh

set -e
cd "$(dirname "$0")"

# venv
[ -d ".venv" ] && VENV=".venv" || { [ -d "venv" ] && VENV="venv"; } || { [ -d "../venv" ] && VENV="../venv"; }
[ -z "$VENV" ] && { echo "❌ Создайте .venv: python3 -m venv .venv"; exit 1; }
PY="$VENV/bin/python"
source "$VENV/bin/activate"

# Загрузка Yandex API Key
if [ -f "yandex_api_env.sh" ]; then
    source yandex_api_env.sh
    echo "✓ yandex_api_env.sh загружен"
elif [ -z "$YANDEX_API_KEY" ]; then
    echo "❌ Задайте YANDEX_API_KEY и YANDEX_FOLDER_ID"
    echo "   Создайте yandex_api_env.sh (см. yandex_api_env.example.sh) или:"
    echo "   export YANDEX_API_KEY=... YANDEX_FOLDER_ID=..."
    exit 1
fi

echo ""
echo "=== Шаг 1: Диагностика Yandex TTS ==="
"$PY" diagnose_yandex_401.py || { echo "❌ Диагностика не пройдена"; exit 1; }

echo ""
echo "=== Шаг 2: Тест синтеза через API ==="
# Запуск сервера в фоне
"$PY" run_app.py &
PID=$!
trap "kill $PID 2>/dev/null" EXIT

# Ждём запуска
sleep 3

# Тест синтеза
RESP=$(curl -s -o /tmp/tts_test.mp3 -w "%{http_code}" \
    -X POST "http://127.0.0.1:8084/synthesize_premium" \
    -F "text=Привет" \
    -F "voice=alena" \
    -F "language=ru-RU" \
    -F "format=mp3" \
    -F "sampleRate=48000" \
    2>/dev/null || echo "000")

kill $PID 2>/dev/null
trap - EXIT

if [ "$RESP" = "200" ] && [ -s /tmp/tts_test.mp3 ]; then
    SIZE=$(stat -f%z /tmp/tts_test.mp3 2>/dev/null || stat -c%s /tmp/tts_test.mp3 2>/dev/null)
    echo "✓ Синтез OK: HTTP 200, аудио $(($SIZE / 1024)) KB"
    rm -f /tmp/tts_test.mp3
else
    echo "❌ Синтез не прошёл: HTTP $RESP"
    [ -f /tmp/tts_test.mp3 ] && head -c 200 /tmp/tts_test.mp3 | xxd 2>/dev/null || true
    exit 1
fi

echo ""
echo "✅ Все тесты пройдены. TTS работает."
exit 0

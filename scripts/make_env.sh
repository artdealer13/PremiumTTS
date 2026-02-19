#!/usr/bin/env bash
# =============================================================================
# make_env.sh — создаёт .env из yandex_api_env.sh (запускать на macOS)
#
# После создания скопируй .env на Ubuntu:
#   scp .env user@ubuntu-laptop:~/PremiumTTS/
# или через USB / общую папку
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f "yandex_api_env.sh" ]]; then
    echo "❌ yandex_api_env.sh не найден"
    exit 1
fi

if [[ -f ".env" ]]; then
    echo "⚠️  .env уже существует"
    echo -n "Перезаписать? [y/N]: "
    read -r answer
    [[ "${answer,,}" == "y" ]] || { echo "Отмена."; exit 0; }
fi

set +u
source yandex_api_env.sh
set -u

if [[ -z "${YANDEX_API_KEY:-}" ]] || [[ -z "${YANDEX_FOLDER_ID:-}" ]]; then
    echo "❌ YANDEX_API_KEY или YANDEX_FOLDER_ID не заданы в yandex_api_env.sh"
    exit 1
fi

SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))" 2>/dev/null || date +%s%N | sha256sum | head -c 64)

cat > .env <<EOF
# =============================================================================
# MAgNOlia TTS — конфигурация
# Экспортировано с macOS: $(date)
# ФАЙЛ СОДЕРЖИТ СЕКРЕТЫ — не коммить в git!
# =============================================================================

# ── Yandex Cloud API ──────────────────────────────────────────────────────────
YANDEX_API_KEY=${YANDEX_API_KEY}
YANDEX_FOLDER_ID=${YANDEX_FOLDER_ID}

# ── Сервер ────────────────────────────────────────────────────────────────────
HOST=127.0.0.1
PORT=8084
ENVIRONMENT=development
DEBUG=false

# ── Логи ──────────────────────────────────────────────────────────────────────
LOG_LEVEL=INFO

# ── Аудио ─────────────────────────────────────────────────────────────────────
AUDIO_FILES_DIR=audio_files
DEFAULT_FORMAT=mp3
DEFAULT_SAMPLE_RATE=48000

# ── База данных ────────────────────────────────────────────────────────────────
DATABASE_URL=sqlite:///./tts_database.db

# ── Безопасность ──────────────────────────────────────────────────────────────
SECRET_KEY=${SECRET_KEY}
CORS_ORIGINS=http://localhost:8084,http://127.0.0.1:8084

# ── Производительность ────────────────────────────────────────────────────────
CACHE_TTL=3600
REQUEST_TIMEOUT=60
MAX_CONCURRENT_REQUESTS=10
EOF

echo "✅ .env создан"
echo ""
echo "Скопируй на Ubuntu одним из способов:"
echo "  scp .env username@ubuntu-ip:~/PremiumTTS/.env"
echo "  — или вручную через USB / облако"
echo ""
echo "На Ubuntu после копирования:"
echo "  ./scripts/setup_ubuntu.sh   (один раз)"
echo "  ./start_premium.sh          (каждый раз)"

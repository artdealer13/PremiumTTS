#!/usr/bin/env bash
# =============================================================================
# MAgNOlia TTS — быстрый старт
# Первый раз: сначала запусти ./scripts/setup_ubuntu.sh
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# ── Виртуальное окружение ────────────────────────────────────────────────────
if [[ ! -d ".venv" ]]; then
    echo "❌ .venv не найден. Запусти сначала: ./scripts/setup_ubuntu.sh"
    exit 1
fi

# shellcheck source=/dev/null
source .venv/bin/activate

# ── Проверка конфигурации ─────────────────────────────────────────────────────
# Загружаем .env если python-dotenv не захватит его сам
if [[ ! -f ".env" ]]; then
    # Fallback: попробуем yandex_api_env.sh (совместимость с macOS)
    if [[ -f "yandex_api_env.sh" ]]; then
        echo "🔑 Loading Yandex API credentials..."
        set +u
        source "yandex_api_env.sh"
        set -u
        
        # Проверка что ключи загружены
        if [[ -n "${YANDEX_API_KEY:-}" ]]; then
            echo "✅ YANDEX_API_KEY loaded (${#YANDEX_API_KEY} chars)"
        fi
        if [[ -n "${YANDEX_FOLDER_ID:-}" ]]; then
            echo "✅ YANDEX_FOLDER_ID: $YANDEX_FOLDER_ID"
        fi
    else
        echo "⚠️  Warning: No .env or yandex_api_env.sh found"
        echo "   App will start but synthesis may fail without credentials"
        echo "   See: QUICKSTART.md or YANDEX_SETUP.md"
    fi
fi

# ── Проверка зависимостей (только если requirements изменились) ───────────────
MARKER=".venv/.deps_installed"

calc_file_hash() {
    local file_path="$1"
    if command -v md5sum >/dev/null 2>&1; then
        md5sum "$file_path" | cut -d' ' -f1
        return
    fi
    if command -v md5 >/dev/null 2>&1; then
        md5 -q "$file_path"
        return
    fi
    if command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$file_path" | cut -d' ' -f1
        return
    fi
    echo "none"
}

REQ_HASH=$(calc_file_hash config/requirements.txt)
PREV_HASH=$(cat "$MARKER" 2>/dev/null || echo "")

if [[ "$REQ_HASH" != "$PREV_HASH" ]]; then
    echo "📦 Обнаружено обновление requirements.txt — ставлю зависимости..."
    python -m pip install -r config/requirements.txt -q
    echo "$REQ_HASH" > "$MARKER"
fi

# ── Директории ───────────────────────────────────────────────────────────────
mkdir -p audio_files logs

# ── Запуск ────────────────────────────────────────────────────────────────────
echo "🎙️  MAgNOlia TTS → http://127.0.0.1:8084   (Ctrl+C для остановки)"
exec python run_app.py

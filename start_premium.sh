#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

VENV_DIR=".venv"
PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "🎙️ MAgNOlia TTS старт..."

echo "[1/5] Проверка Python"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "❌ Не найден $PYTHON_BIN. Установите Python 3.10+"
  exit 1
fi

echo "[2/5] Проверка FFmpeg"
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "❌ FFmpeg не найден. На Ubuntu: sudo apt install -y ffmpeg"
  exit 1
fi

echo "[3/5] Подготовка virtualenv"
if [[ ! -d "$VENV_DIR" ]]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"

echo "[4/5] Установка зависимостей"
python -m pip install --upgrade pip setuptools wheel >/dev/null
python -m pip install -r config/requirements.txt

echo "[5/5] Загрузка env (если есть)"
if [[ -f "yandex_api_env.sh" ]]; then
  set +u
  source "yandex_api_env.sh"
  set -u
  echo "✅ Переменные из yandex_api_env.sh загружены"
fi

echo "🚀 Запуск приложения: http://127.0.0.1:8084"
exec python run_app.py

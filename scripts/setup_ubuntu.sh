#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "🐧 Настройка PremiumTTS для Ubuntu"

if [[ -f /etc/os-release ]]; then
  . /etc/os-release
  if [[ "${ID:-}" != "ubuntu" ]]; then
    echo "⚠️ Обнаружена не Ubuntu система (${ID:-unknown}). Скрипт продолжит работу."
  fi
fi

if ! command -v sudo >/dev/null 2>&1; then
  echo "❌ Нужен sudo для установки системных зависимостей"
  exit 1
fi

echo "[1/4] Установка системных пакетов"
sudo apt update
sudo apt install -y \
  python3 \
  python3-venv \
  python3-pip \
  ffmpeg \
  git \
  curl \
  build-essential \
  libffi-dev \
  libssl-dev

echo "[2/4] Создание virtualenv"
if [[ ! -d ".venv" ]]; then
  python3 -m venv .venv
fi
source .venv/bin/activate

echo "[3/4] Установка Python зависимостей"
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r config/requirements.txt

echo "[4/4] Финал"
chmod +x start_premium.sh || true

echo "✅ Готово"
echo "Следующий шаг:"
echo "  ./start_premium.sh"

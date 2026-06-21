#!/usr/bin/env bash
# Останавливает старый uvicorn на :8000 и запускает новый.
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${1:-8000}"
PIDS=$(lsof -ti tcp:"$PORT" 2>/dev/null || true)
if [[ -n "$PIDS" ]]; then
  echo "Останавливаю процессы на порту $PORT: $PIDS"
  kill $PIDS 2>/dev/null || true
  sleep 1
fi

exec ./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "$PORT"

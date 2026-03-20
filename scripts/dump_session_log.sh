#!/usr/bin/env bash
# Использование: ./scripts/dump_session_log.sh [N]
# Выводит последние N строк logs/app.log и хвост errors.log
# в формате, пригодном для копирования в ИИ.

set -e

N=${1:-200}
LOG_DIR="logs"
APP_LOG="$LOG_DIR/app.log"
ERR_LOG="$LOG_DIR/errors.log"

echo "=== PremiumTTS Log Dump ==="
echo "File: $APP_LOG"
echo "Lines: last $N"
echo "Generated at: $(date)"
echo

if [ -f "$APP_LOG" ]; then
  tail -n "$N" "$APP_LOG"
else
  echo "(no app.log found)"
fi

echo
echo "=== Last 50 error lines ==="
if [ -f "$ERR_LOG" ]; then
  tail -n 50 "$ERR_LOG"
else
  echo "(no errors.log found)"
fi

echo
echo "=== End of dump ==="

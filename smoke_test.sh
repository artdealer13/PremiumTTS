#!/bin/bash
# Быстрый дымовой тест (2–3 сек). Если зависает — запускайте в Terminal.app, не в Cursor.

set -e
cd "$(dirname "$0")"
[ -d ".venv" ] && VENV=".venv" || { [ -d "venv" ] && VENV="venv"; } || { [ -d "../venv" ] && VENV="../venv"; }
[ -z "$VENV" ] && { echo "Create .venv first."; exit 1; }
PY="$VENV/bin/python"
"$PY" -m pytest tests/test_dependencies.py tests/test_timeouts.py -v --tb=short -q
echo "OK"

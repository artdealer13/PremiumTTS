#!/bin/bash
# Быстрый коммит + пуш. Запускать в Terminal.app (не в Cursor — там терминал зависает).
# Снижает риск зайти в тупик: всё сохранено в git и на remote.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if REPO_ROOT="$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel 2>/dev/null)"; then
    cd "$REPO_ROOT"
else
    REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
    cd "$REPO_ROOT"
fi

if [ ! -d .git ]; then
    echo "Не git-репозиторий. Инициализация: git init && git add -A && git commit -m 'Initial'"
    exit 1
fi

if [ -z "$(git status --porcelain)" ]; then
    echo "Нет изменений для коммита."
    exit 0
fi

git add -A
MSG="${1:-Save: mix tests, perf doc, segment limit, next priorities}"
git commit -m "$MSG"

if git remote get-url origin &>/dev/null; then
    echo "Пуш на origin..."
    (git push origin main || git push origin master || git push) 2>/dev/null || true
    echo "Готово: коммит + пуш."
else
    echo "Готово: коммит локально. Remote не настроен — push не выполнялся."
fi

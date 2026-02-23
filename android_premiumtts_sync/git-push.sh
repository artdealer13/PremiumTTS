#!/bin/bash
# Коммит и пуш на GitHub
# Использование:
#   ./git-push.sh "сообщение коммита"
#   ./git-push.sh                    # спросит сообщение
#   ./git-push.sh -n "сообщение"     # dry-run: показать, что будет, без коммита

set -e
cd "$(dirname "$0")"

DRY_RUN=false
MSG=""

# Парсинг аргументов
while [[ $# -gt 0 ]]; do
    case $1 in
        -n|--dry-run)
            DRY_RUN=true
            shift
            ;;
        *)
            MSG="$MSG $1"
            shift
            ;;
    esac
done
MSG=$(echo "$MSG" | xargs)

# Проверка git
if ! git rev-parse --git-dir > /dev/null 2>&1; then
    echo "❌ Ошибка: это не git-репозиторий"
    exit 1
fi

# Сообщение коммита
if [ -z "$MSG" ]; then
    echo "Сообщение коммита:"
    read -r MSG
fi

if [ -z "$MSG" ]; then
    echo "❌ Ошибка: сообщение коммита не может быть пустым"
    exit 1
fi

echo ""
echo "=========================================="
echo "  PremiumTTS — коммит и пуш"
echo "=========================================="
echo ""

echo "→ git add ."
git add .

echo ""
echo "→ git status"
git status --short

# Есть ли изменения?
if git diff --cached --quiet 2>/dev/null; then
    echo ""
    echo "Нет изменений для коммита."
    if [ "$DRY_RUN" = false ]; then
        echo "Пушу существующие коммиты..."
        git push
    fi
    echo ""
    echo "✓ Готово"
    exit 0
fi

if [ "$DRY_RUN" = true ]; then
    echo ""
    echo "--- DRY RUN (без коммита) ---"
    echo "Будет выполнено:"
    echo "  git commit -m \"$MSG\""
    echo "  git push"
    echo ""
    echo "Запустите без -n для реального коммита."
    exit 0
fi

echo ""
echo "→ git commit -m \"$MSG\""
git commit -m "$MSG"

echo ""
echo "→ git push"
git push

echo ""
echo "=========================================="
echo "  ✓ Готово"
echo "=========================================="
echo ""

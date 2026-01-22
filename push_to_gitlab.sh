#!/bin/bash
# Автоматическая отправка на GitLab

set -e

echo "🚀 Отправка PremiumTTS на GitLab"
echo ""

# Проверка что мы в git репозитории
if [ ! -d .git ]; then
    echo "❌ Ошибка: это не git репозиторий"
    exit 1
fi

# Проверка что все закоммичено
if [ -n "$(git status --porcelain)" ]; then
    echo "⚠️  Есть незакоммиченные изменения:"
    git status --short
    echo ""
    read -p "Закоммитить все изменения? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        git add -A
        git commit -m "Auto commit before push"
    else
        echo "❌ Отмена: сначала закоммитьте изменения"
        exit 1
    fi
fi

# Проверка remote
if git remote | grep -q "^origin$"; then
    echo "✅ Remote 'origin' уже настроен"
    git remote -v
    echo ""
    read -p "Отправить на GitLab? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "📤 Отправка на GitLab..."
        git push -u origin main || git push -u origin master
        echo "✅ Успешно отправлено!"
    else
        echo "❌ Отмена"
    fi
else
    echo "⚠️  Remote 'origin' не настроен"
    echo ""
    echo "Для настройки выполните:"
    echo "  git remote add origin YOUR_GITLAB_URL"
    echo "  git push -u origin main"
    echo ""
    read -p "Ввести URL GitLab репозитория сейчас? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "Введите URL (например: https://gitlab.com/username/PremiumTTS.git): " GITLAB_URL
        if [ -n "$GITLAB_URL" ]; then
            git remote add origin "$GITLAB_URL"
            echo "✅ Remote добавлен"
            echo "📤 Отправка на GitLab..."
            git push -u origin main || git push -u origin master
            echo "✅ Успешно отправлено!"
        else
            echo "❌ URL не введен"
        fi
    fi
fi

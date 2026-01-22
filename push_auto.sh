#!/bin/bash
# Автоматическая отправка на GitHub или GitLab через CLI

set -e

echo "🚀 Автоматическая отправка PremiumTTS"
echo ""

# Проверка что мы в git репозитории
if [ ! -d .git ]; then
    echo "❌ Ошибка: это не git репозиторий"
    exit 1
fi

# Проверка незакоммиченных изменений
if [ -n "$(git status --porcelain)" ]; then
    echo "⚠️  Есть незакоммиченные изменения:"
    git status --short
    echo ""
    read -p "Закоммитить все изменения? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        git add -A
        git commit -m "Auto commit: $(date +%Y-%m-%d)"
    fi
fi

# Проверка GitHub CLI
if command -v gh &> /dev/null; then
    if gh auth status &> /dev/null; then
        echo "✅ GitHub CLI найден и авторизован"
        echo ""
        read -p "Отправить на GitHub? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            # Проверка существующего remote
            if git remote | grep -q "^origin$"; then
                REMOTE_URL=$(git remote get-url origin)
                if [[ $REMOTE_URL == *"github.com"* ]]; then
                    echo "📤 Отправка на GitHub (существующий remote)..."
                    git push -u origin main || git push -u origin master
                    echo "✅ Успешно отправлено на GitHub!"
                    exit 0
                fi
            fi
            
            # Создать новый репозиторий на GitHub
            echo "📤 Создание репозитория на GitHub..."
            REPO_NAME="PremiumTTS"
            read -p "Имя репозитория [$REPO_NAME]: " INPUT_NAME
            REPO_NAME=${INPUT_NAME:-$REPO_NAME}
            
            read -p "Публичный (public) или приватный (private)? [public]: " VISIBILITY
            VISIBILITY=${VISIBILITY:-public}
            
            if gh repo create "$REPO_NAME" --$VISIBILITY --source=. --remote=origin --push; then
                echo "✅ Успешно создан и отправлен на GitHub!"
                echo "🔗 URL: https://github.com/$(gh api user --jq .login)/$REPO_NAME"
                exit 0
            else
                echo "❌ Ошибка создания репозитория"
            fi
        fi
    else
        echo "⚠️  GitHub CLI найден, но не авторизован"
        echo "   Выполните: gh auth login"
    fi
fi

# Проверка GitLab CLI
if command -v glab &> /dev/null; then
    if glab auth status &> /dev/null; then
        echo "✅ GitLab CLI найден и авторизован"
        echo ""
        read -p "Отправить на GitLab? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            REPO_NAME="PremiumTTS"
            read -p "Имя репозитория [$REPO_NAME]: " INPUT_NAME
            REPO_NAME=${INPUT_NAME:-$REPO_NAME}
            
            read -p "Публичный (public) или приватный (private)? [private]: " VISIBILITY
            VISIBILITY=${VISIBILITY:-private}
            
            if glab repo create "$REPO_NAME" --$VISIBILITY --push --remote=origin; then
                echo "✅ Успешно создан и отправлен на GitLab!"
                exit 0
            else
                echo "❌ Ошибка создания репозитория"
            fi
        fi
    else
        echo "⚠️  GitLab CLI найден, но не авторизован"
        echo "   Выполните: glab auth login"
    fi
fi

# Если CLI не найдены - ручной способ
echo ""
echo "⚠️  CLI не найдены или не авторизованы"
echo ""
echo "Варианты:"
echo "1. GitHub CLI: brew install gh && gh auth login"
echo "2. GitLab CLI: brew install glab && glab auth login"
echo "3. Ручной способ:"
echo "   - Создайте репозиторий на GitHub/GitLab"
echo "   - git remote add origin YOUR_URL"
echo "   - git push -u origin main"

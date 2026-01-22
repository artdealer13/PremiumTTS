#!/bin/bash
# Скрипт для проверки уязвимостей в зависимостях

echo "🔍 Проверка уязвимостей в зависимостях..."
echo ""

# Проверить установлен ли pip-audit
if ! command -v pip-audit &> /dev/null; then
    echo "⚠️  pip-audit не установлен. Устанавливаю..."
    pip install pip-audit
fi

echo "📋 Проверяю requirements.txt..."
pip-audit --requirement config/requirements.txt

echo ""
echo "📊 Проверяю устаревшие пакеты..."
pip list --outdated

echo ""
echo "✅ Проверка завершена!"
echo ""
echo "💡 Рекомендации:"
echo "  1. Если найдены уязвимости - обновить пакеты"
echo "  2. См. UPDATE_STRATEGY.md для безопасного обновления"
echo "  3. Всегда запускать тесты после обновления"

#!/bin/bash
# Скрипт для назначения роли SpeechKit сервисному аккаунту

FOLDER_ID="b1g3uec2d4jedr6ik9lp"
SA_ID="ajefp15v5oqpjtoit669"

echo "🔧 Назначение роли ai.speechkit-tts.user..."
echo "   Сервисный аккаунт: $SA_ID"
echo "   Каталог: $FOLDER_ID"
echo ""

# Проверка установки yc CLI
if ! command -v yc &> /dev/null; then
    echo "❌ Yandex Cloud CLI (yc) не установлен"
    echo "   Установите: https://cloud.yandex.ru/docs/cli/quickstart"
    echo "   Или назначьте роль через веб-консоль: https://console.cloud.yandex.ru/"
    exit 1
fi

# Назначение роли
yc resource-manager folder add-access-binding "$FOLDER_ID" \
  --role ai.speechkit-tts.user \
  --service-account-id "$SA_ID"

if [ $? -eq 0 ]; then
    echo "✅ Роль успешно назначена!"
    echo "⏳ Подождите 2-3 минуты для обновления прав..."
    echo ""
    echo "Затем запустите проверку:"
    echo "  python diagnose_yandex_401.py"
else
    echo "❌ Ошибка при назначении роли"
    echo "   Назначьте роль вручную через консоль: https://console.cloud.yandex.ru/"
fi

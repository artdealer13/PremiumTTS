#!/bin/bash
# Запуск теста РЕАЛЬНОГО Yandex SpeechKit API
#
# Требования:
# - Ключи в local.properties (см. KEYS_SETUP.md)
# - Build → Rebuild Project после добавления ключей
# - Эмулятор или устройство с интернетом
#
# Если ключи не настроены — тест будет пропущен (assumeTrue)

set -e
cd "$(dirname "$0")"

echo "→ Запуск теста реального API (TTSRepositoryRealApiTest)"
echo "  Нужен эмулятор или устройство с интернетом!"
echo ""

./gradlew connectedDebugAndroidTest \
  -Pandroid.testInstrumentationRunnerArguments.class=com.example.premiumtts.data.repository.TTSRepositoryRealApiTest

echo ""
echo "✓ Готово"

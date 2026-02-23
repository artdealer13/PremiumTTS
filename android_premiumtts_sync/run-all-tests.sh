#!/bin/bash
# Запуск ВСЕХ тестов одной командой
# Unit-тесты → Instrumented-тесты (нужен эмулятор или телефон по USB)
# Если нет устройства: ./gradlew testDebugUnitTest — только unit-тесты

set -e
cd "$(dirname "$0")"

echo "=========================================="
echo "  PremiumTTS — полный прогон тестов"
echo "=========================================="
echo ""

# 1. Unit-тесты (всегда, без устройства)
echo "▶ Unit-тесты (ConfigReader, JwtGenerator, TTSRepository, ErrorMessages, TextProcessor, LanguageDetector, VoiceManager, AudioQuality)..."
./gradlew testDebugUnitTest --no-daemon
echo "✓ Unit-тесты пройдены"
echo ""

# 2. Instrumented-тесты (нужен эмулятор или телефон)
echo "▶ Instrumented-тесты (FileManager, NotificationHelper, ExampleInstrumentedTest)..."
echo "  Требуется: запущенный эмулятор или телефон по USB"
./gradlew connectedDebugAndroidTest --no-daemon
echo "✓ Instrumented-тесты пройдены"
echo ""

echo "=========================================="
echo "  ✓ ВСЕ ТЕСТЫ ПРОЙДЕНЫ"
echo "=========================================="
echo ""
echo "Отчёты:"
echo "  Unit:        app/build/reports/tests/testDebugUnitTest/index.html"
echo "  Instrumented: app/build/reports/androidTests/connected/index.html"

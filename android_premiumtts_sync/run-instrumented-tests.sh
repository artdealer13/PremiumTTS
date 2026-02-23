#!/bin/bash
# Запуск instrumented-тестов из терминала (без лагов Android Studio)
# Перед запуском: запусти эмулятор или подключи телефон по USB

cd "$(dirname "$0")"

# adb может быть не в PATH — проверяем через ANDROID_HOME
if command -v adb &>/dev/null; then
    echo "Подключённые устройства:"
    adb devices
elif [ -n "$ANDROID_HOME" ] && [ -f "$ANDROID_HOME/platform-tools/adb" ]; then
    echo "Подключённые устройства:"
    "$ANDROID_HOME/platform-tools/adb" devices
else
    echo "adb не найден (не критично — Gradle сам проверит устройства)"
fi

echo ""
echo "Запуск instrumented-тестов..."
./gradlew connectedDebugAndroidTest --no-daemon

echo ""
echo "Результаты: app/build/reports/androidTests/connected/index.html"

#!/bin/bash
# Быстрая сборка APK
# Использование: ./build-apk.sh [debug|release]
# По умолчанию: debug (быстрее, без подписи)

set -e
cd "$(dirname "$0")"

BUILD_TYPE="${1:-debug}"

case "$BUILD_TYPE" in
    debug)
        echo "▶ Сборка debug APK..."
        ./gradlew assembleDebug --no-daemon
        APK_PATH="app/build/outputs/apk/debug/app-debug.apk"
        ;;
    release)
        echo "▶ Сборка release APK..."
        ./gradlew assembleRelease --no-daemon
        APK_PATH="app/build/outputs/apk/release/app-release-unsigned.apk"
        ;;
    *)
        echo "Использование: ./build-apk.sh [debug|release]"
        exit 1
        ;;
esac

echo ""
echo "✓ Готово"
echo ""
echo "APK: $APK_PATH"
echo ""
echo "Установка на устройство: adb install -r $APK_PATH"

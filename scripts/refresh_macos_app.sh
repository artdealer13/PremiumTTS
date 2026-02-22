#!/bin/bash

# Refresh macOS App cache for MAgNOlia TTS
# Use this when the app icon launches old version or doesn't work properly

APP_NAME="MAgNOlia TTS"
APP_DIR="$HOME/Applications/$APP_NAME.app"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$PROJECT_DIR"

echo "🔄 Обновление кэша macOS для MAgNOlia TTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Check if app exists
if [ ! -d "$APP_DIR" ]; then
    echo "❌ Приложение не найдено: $APP_DIR"
    echo "💡 Сначала создайте приложение: ./scripts/create_macos_app.sh"
    exit 1
fi

# Step 1: Пересоздать приложение
echo "🔨 Шаг 1/4: Пересоздание .app bundle..."
./scripts/create_macos_app.sh

# Step 2: Удалить атрибуты карантина
echo "🔓 Шаг 2/4: Снятие карантина macOS..."
xattr -cr "$APP_DIR" 2>/dev/null || true

# Step 3: Обновить timestamp чтобы macOS заметил изменения
echo "⏰ Шаг 3/4: Обновление временных меток..."
touch "$APP_DIR"
touch "$APP_DIR/Contents/Info.plist"

# Step 4: Очистить кэш Launch Services
echo "🧹 Шаг 4/4: Очистка кэша Launch Services..."

# Register the app with Launch Services
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP_DIR"

# Refresh Launch Services database (без -kill, так как эта опция устарела)
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -r -domain local -domain system -domain user

# Restart Dock to refresh icons
echo "🔄 Перезапуск Dock..."
killall Dock

# Optional: Restart Finder
# echo "🔄 Перезапуск Finder..."
# killall Finder

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Кэш успешно очищен!"
echo ""
echo "🎯 Что дальше:"
echo "   1. Подождите 2-3 секунды пока Dock перезапустится"
echo "   2. Попробуйте запустить приложение снова"
echo "   3. Если не помогло — перезагрузите macOS"
echo ""
echo "💡 Приложение: $APP_DIR"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

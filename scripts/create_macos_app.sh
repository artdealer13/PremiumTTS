#!/bin/bash

# Create macOS App for MAgNOlia TTS
APP_NAME="MAgNOlia TTS"
APP_DIR="$HOME/Applications/$APP_NAME.app"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$PROJECT_DIR"

echo "🎙️ Создание macOS приложения MAgNOlia TTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Remove existing app if it exists
if [ -d "$APP_DIR" ]; then
    echo "🗑️  Удаление старой версии..."
    rm -rf "$APP_DIR"
fi

# Create app directory structure
echo "📁 Создание структуры приложения..."
mkdir -p "$MACOS_DIR"
mkdir -p "$RESOURCES_DIR"

# Create icon if not exists
if [ ! -f "AppIcon.icns" ]; then
    echo "🎨 Создание иконки..."
    "$SCRIPT_DIR/create_icon.sh"
fi

# Copy icon to Resources
if [ -f "AppIcon.icns" ]; then
    echo "📋 Копирование иконки..."
    cp "AppIcon.icns" "$RESOURCES_DIR/"
fi

# Create the main executable script
echo "📝 Создание запускающего скрипта..."
cat > "$MACOS_DIR/MAgNOliaTTS" << EOF
#!/bin/bash

# Путь к проекту
PROJECT_DIR="$PROJECT_DIR"

# В Finder PATH обычно урезан, поэтому добавляем стандартные пути
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:\$PATH"

# Переходим в директорию проекта
cd "\$PROJECT_DIR" || exit 1

# Проверяем виртуальное окружение
if [ -d ".venv" ]; then
    source .venv/bin/activate
elif [ -d "venv" ]; then
    source venv/bin/activate
fi

# Каталог и файл логов
LOG_DIR="\$PROJECT_DIR/logs"
LOG_FILE="\$LOG_DIR/macos_app.log"
mkdir -p "\$LOG_DIR"

# Если уже запущено — просто открыть браузер
if lsof -i :8084 >/dev/null 2>&1; then
    open "http://127.0.0.1:8084" >/dev/null 2>&1 || true
    exit 0
fi

# Запуск в фоне с логированием
nohup "\$PROJECT_DIR/start_premium.sh" >> "\$LOG_FILE" 2>&1 &

# Небольшая пауза и открытие браузера
sleep 2
open "http://127.0.0.1:8084" >/dev/null 2>&1 || true

exit 0

EOF

# Make the launcher executable
chmod +x "$MACOS_DIR/MAgNOliaTTS"

# Create Info.plist
echo "📄 Создание Info.plist..."
cat > "$CONTENTS_DIR/Info.plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>MAgNOlia TTS</string>
    <key>CFBundleDisplayName</key>
    <string>MAgNOlia TTS</string>
    <key>CFBundleExecutable</key>
    <string>MAgNOliaTTS</string>
    <key>CFBundleIdentifier</key>
    <string>com.magnolia.tts</string>
    <key>CFBundleVersion</key>
    <string>2.0.0</string>
    <key>CFBundleShortVersionString</key>
    <string>2.0.0</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
    <key>LSMinimumSystemVersion</key>
    <string>10.13</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>LSApplicationCategoryType</key>
    <string>public.app-category.productivity</string>
</dict>
</plist>
EOF

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ macOS приложение создано!"
echo ""
echo "📍 Расположение: $APP_DIR"
echo ""
echo "🚀 Для запуска:"
echo "   1. Откройте Finder"
echo "   2. Перейдите в папку Applications"
echo "   3. Найдите 'MAgNOlia TTS'"
echo "   4. Двойной клик для запуска!"
echo ""
echo "💡 Или перетащите в Dock для быстрого доступа"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" 
#!/bin/bash

# Create macOS App for MAgNOlia TTS
APP_NAME="MAgNOlia TTS"
APP_DIR="$HOME/Applications/$APP_NAME.app"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"
CURRENT_DIR="$(pwd)"

echo "🎙️ Creating macOS App Bundle for MAgNOlia TTS"
echo "🌟 Powered by Maksim Novihin"
echo "🌟 Powered by Maksim Novihin"

# Remove existing app if it exists
if [ -d "$APP_DIR" ]; then
    rm -rf "$APP_DIR"
fi

# Create app directory structure
mkdir -p "$MACOS_DIR"
mkdir -p "$RESOURCES_DIR"

# Create the main executable script
cat > "$MACOS_DIR/launch_premium_tts" << 'EOF'
#!/bin/bash

# Get the directory where this app is located
PROJECT_DIR="/Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS"

# Change to project directory
cd "$PROJECT_DIR" || exit 1

# Activate virtual environment
source ../venv/bin/activate

# Start the application
python3 run_app.py
EOF

# Make the launcher executable
chmod +x "$MACOS_DIR/launch_premium_tts"

# Create Info.plist
cat > "$CONTENTS_DIR/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>MAgNOlia TTS</string>
    <key>CFBundleExecutable</key>
    <string>launch_premium_tts</string>
    <key>CFBundleIdentifier</key>
    <string>com.magnolia.tts</string>
    <key>CFBundleVersion</key>
    <string>2.0.0</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
</dict>
</plist>
EOF

echo "✅ macOS App created at: $APP_DIR"
echo "🚀 Double-click to launch!" 
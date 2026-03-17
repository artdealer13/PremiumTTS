#!/bin/bash
# Создание иконки для macOS приложения MAgNOlia TTS

ICON_FILE="app_icon.png"
ICONSET_DIR="AppIcon.iconset"
ICNS_FILE="AppIcon.icns"
# iconutil requires output filename with .icns extension.
TMP_ICNS_FILE="AppIcon.tmp.icns"
GENERATED_TEMP_ICON=0

echo "🎨 Создание иконки для MAgNOlia TTS..."

# Создаем временную директорию для iconset
mkdir -p "$ICONSET_DIR"

# Если пользователь уже положил app_icon.png, используем его как источник.
if [ -f "$ICON_FILE" ]; then
    echo "   Найден пользовательский $ICON_FILE — используем его"
else
    # Создаем простую PNG иконку с помощью Python
    echo "   Используем Python для создания иконки..."
    python << 'PYTHON_SCRIPT'
try:
    from PIL import Image, ImageDraw, ImageFont
    
    # Создаем изображение с градиентом
    size = 1024
    img = Image.new('RGB', (size, size))
    draw = ImageDraw.Draw(img)
    
    # Рисуем градиент
    for y in range(size):
        r = int(79 + (124 - 79) * y / size)
        g = int(70 + (58 - 70) * y / size)
        b = int(229 + (237 - 229) * y / size)
        draw.rectangle([(0, y), (size, y+1)], fill=(r, g, b))
    
    # Рисуем круглый фон для иконки
    draw.ellipse([100, 100, 924, 924], fill=(255, 255, 255, 50))
    
    # Добавляем большую букву M
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 600)
    except:
        font = ImageFont.load_default()
    
    # Рисуем M
    bbox = draw.textbbox((0, 0), "M", font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    x = (size - text_width) // 2
    y = (size - text_height) // 2 - 100
    
    draw.text((x, y), "M", fill='white', font=font)
    
    # Добавляем подпись TTS
    try:
        font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 120)
    except:
        font_small = ImageFont.load_default()
    
    draw.text((size//2, size - 180), "TTS", fill='white', anchor='mm', font=font_small)
    
    img.save('app_icon.png')
    print("✓ Иконка создана с помощью Pillow")
    
except ImportError:
    # Если PIL не доступен, создаем базовую иконку
    import subprocess
    import sys
    
    # Создаем простую квадратную иконку градиентом через sips
    # Сначала создаем пустой файл
    subprocess.run([
        'sips', '-z', '1024', '1024',
        '/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/GenericDocumentIcon.icns',
        '--out', 'app_icon.png'
    ], capture_output=True)
    
    print("✓ Создана базовая иконка")
PYTHON_SCRIPT

    if [ -f "$ICON_FILE" ]; then
        GENERATED_TEMP_ICON=1
    fi
fi

if [ ! -f "$ICON_FILE" ]; then
    echo "   Создание fallback иконки..."
    # Используем системную иконку как основу
    sips -s format png \
        /System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/GenericApplicationIcon.icns \
        --out app_icon.png &> /dev/null
fi

if [ ! -f "$ICON_FILE" ]; then
    echo "❌ Не удалось создать иконку. Приложение будет использовать стандартную иконку macOS."
    rm -rf "$ICONSET_DIR"
    exit 0
fi

echo "   Генерация iconset для разных размеров..."

# Создаем иконки всех необходимых размеров
for size in 16 32 128 256 512; do
    sips -z $size $size "$ICON_FILE" --out "$ICONSET_DIR/icon_${size}x${size}.png" &> /dev/null
    size2=$((size * 2))
    sips -z $size2 $size2 "$ICON_FILE" --out "$ICONSET_DIR/icon_${size}x${size}@2x.png" &> /dev/null
done

# Создаем .icns файл
echo "   Конвертация в .icns..."
if iconutil -c icns "$ICONSET_DIR" -o "$TMP_ICNS_FILE" &> /dev/null && [ -s "$TMP_ICNS_FILE" ]; then
    mv -f "$TMP_ICNS_FILE" "$ICNS_FILE"
    echo "✅ Иконка создана: $ICNS_FILE"
    rm -rf "$ICONSET_DIR"
    if [ "$GENERATED_TEMP_ICON" -eq 1 ]; then
        rm -f "$ICON_FILE"
    fi
else
    rm -f "$TMP_ICNS_FILE"
    rm -rf "$ICONSET_DIR"
    echo "❌ Ошибка при создании .icns файла"
    exit 1
fi

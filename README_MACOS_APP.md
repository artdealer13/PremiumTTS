# 🎙️ MAgNOlia TTS — macOS Приложение

**Создано**: 19 февраля 2026  
**Версия**: 2.0.0  
**Статус**: ✅ Готово к использованию

---

## 🚀 Как запустить

### Способ 1: Двойной клик (самый простой)

1. Откройте **Finder**
2. Перейдите в папку **Applications** (в боковой панели)
3. Найдите **MAgNOlia TTS**
4. **Двойной клик** — приложение запустится!

### Способ 2: Через Spotlight

1. Нажмите **⌘ + Space**
2. Введите **"MAgNOlia TTS"**
3. Нажмите **Enter**

### Способ 3: Через Dock

1. Откройте **Finder** → **Applications**
2. Найдите **MAgNOlia TTS**
3. Перетащите иконку в **Dock** (внизу экрана)
4. Теперь можно запускать одним кликом из Dock!

### Способ 4: Через терминал

```bash
# Из корня проекта:
./open_app.sh

# Или напрямую:
open "$HOME/Applications/MAgNOlia TTS.app"
```

---

## 📍 Расположение приложения

```
/Users/kate/Applications/MAgNOlia TTS.app
```

**Структура:**
```
MAgNOlia TTS.app/
├── Contents/
│   ├── Info.plist          # Метаданные приложения
│   ├── MacOS/
│   │   └── MAgNOliaTTS     # Исполняемый файл (запускает start_premium.sh)
│   └── Resources/
│       └── AppIcon.icns    # Иконка приложения
```

---

## 🔧 Что происходит при запуске

1. macOS запускает `/Contents/MacOS/MAgNOliaTTS`
2. Скрипт переходит в директорию проекта: `/Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS`
3. Активирует виртуальное окружение `.venv`
4. Запускает `./start_premium.sh`
5. `start_premium.sh`:
   - Проверяет Python и FFmpeg
   - Устанавливает зависимости (если нужно)
   - Загружает переменные окружения из `yandex_api_env.sh`
   - Запускает `python run_app.py`
6. Приложение доступно на **http://127.0.0.1:8084**

---

## 🎨 Иконка

Иконка создана автоматически скриптом `scripts/create_icon.sh`:
- **Градиент**: Фиолетово-синий (бренд MAgNOlia)
- **Символ**: Большая буква **M** (MAgNOlia)
- **Подпись**: **TTS** (Text-to-Speech)
- **Формат**: `.icns` (стандарт macOS)

Если хотите заменить иконку:
1. Создайте PNG 1024x1024
2. Сохраните как `app_icon.png` в корне проекта
3. Запустите `./scripts/create_icon.sh`
4. Запустите `./scripts/create_macos_app.sh`

---

## 🔄 Пересборка приложения

Если изменили код или настройки:

```bash
cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS

# Способ 1: Быстрое обновление + очистка кэша (рекомендуется):
./scripts/refresh_macos_app.sh

# Способ 2: Только пересоздать .app bundle:
./scripts/create_macos_app.sh

# Способ 3: Полная пересборка с иконкой:
./scripts/create_icon.sh
./scripts/create_macos_app.sh
./scripts/refresh_macos_app.sh
```

💡 **Важно**: После обновления кода всегда используйте `refresh_macos_app.sh` чтобы macOS увидел изменения!
./scripts/create_icon.sh

# Пересоздать .app bundle:
./scripts/create_macos_app.sh
```

Приложение будет пересоздано в `~/Applications/MAgNOlia TTS.app`

---

## 🛠️ Технические детали

### Info.plist параметры:
```xml
CFBundleName: MAgNOlia TTS
CFBundleIdentifier: com.magnolia.tts
CFBundleVersion: 2.0.0
CFBundleExecutable: MAgNOliaTTS
CFBundleIconFile: AppIcon
LSApplicationCategoryType: public.app-category.productivity
```

### Запускающий скрипт:
```bash
#!/bin/bash
PROJECT_DIR="/Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS"
cd "$PROJECT_DIR" || exit 1

if [ -d ".venv" ]; then
    source .venv/bin/activate
elif [ -d "venv" ]; then
    source venv/bin/activate
fi

./start_premium.sh
```

---

## ⚠️ Troubleshooting

### Приложение не запускается

**Симптом**: При двойном клике ничего не происходит

**Решение**:
```bash
# Проверьте права на исполняемый файл:
chmod +x "$HOME/Applications/MAgNOlia TTS.app/Contents/MacOS/MAgNOliaTTS"

# Проверьте права на start_premium.sh:
chmod +x /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS/start_premium.sh

# Попробуйте запустить вручную:
"$HOME/Applications/MAgNOlia TTS.app/Contents/MacOS/MAgNOliaTTS"
```

### macOS блокирует запуск ("App from unidentified developer")

**Решение**:
1. Откройте **System Settings** → **Privacy & Security**
2. Найдите сообщение про MAgNOlia TTS
3. Нажмите **Open Anyway**

Или через терминал:
```bash
xattr -cr "$HOME/Applications/MAgNOlia TTS.app"
```

### Иконка запускает старую версию приложения

**Симптом**: При запуске через иконку открывается старая версия, хотя код обновлён

**Проблема**: macOS кэширует приложения в Launch Services и не видит изменения

**Решение (автоматическое)**:
```bash
# Запустите скрипт очистки кэша:
cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS
./scripts/refresh_macos_app.sh
```

Скрипт автоматически:
- Пересоздаст .app bundle
- Очистит кэш Launch Services
- Перезапустит Dock
- Обновит все временные метки

**Решение (ручное)**:
```bash
cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS

# 1. Пересоздайте приложение:
./scripts/create_macos_app.sh

# 2. Удалите атрибуты карантина:
xattr -cr "$HOME/Applications/MAgNOlia TTS.app"

# 3. Очистите кэш Launch Services:
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -r -domain local -domain system -domain user

# 4. Перезапустите Dock:
killall Dock
```

### Иконка не отображается

**Решение**:
```bash
# Пересоздайте иконку:
cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS
./scripts/create_icon.sh
./scripts/create_macos_app.sh

# Обновите кэш:
./scripts/refresh_macos_app.sh
```

### Приложение запускается, но сразу закрывается

**Проверьте логи**:
```bash
# Запустите напрямую в терминале чтобы увидеть ошибки:
"$HOME/Applications/MAgNOlia TTS.app/Contents/MacOS/MAgNOliaTTS"

# Или проверьте системные логи:
log show --predicate 'process == "MAgNOliaTTS"' --last 5m
```

**Типичные причины**:
- Не установлен Python: `brew install python@3.10`
- Не установлен FFmpeg: `brew install ffmpeg`
- Отсутствует `.venv`: запустите `./start_premium.sh` вручную сначала

---

## 📦 Альтернативные способы установки

### В системную папку Applications

Если хотите, чтобы приложение было доступно всем пользователям:

```bash
# Скопировать в /Applications:
sudo cp -r "$HOME/Applications/MAgNOlia TTS.app" /Applications/

# Или создать symbolic link:
sudo ln -s "$HOME/Applications/MAgNOlia TTS.app" /Applications/
```

### Добавить в Launchpad

После копирования в `/Applications/` приложение автоматически появится в **Launchpad** (нажмите F4 или свайп 4 пальцами вверх на трекпаде).

---

## 🎯 Преимущества .app bundle

✅ **Один клик** — не нужно открывать терминал  
✅ **Иконка** — красивая брендированная иконка  
✅ **Dock** — можно закрепить в Dock  
✅ **Spotlight** — можно искать через ⌘+Space  
✅ **macOS-native** — выглядит как обычное приложение  
✅ **Auto-venv** — автоматически активирует виртуальное окружение  

---

## 📚 Дополнительные ресурсы

- **Основной README**: [README.md](README.md)
- **Скрипты**: [scripts/README.md](scripts/README.md)
- **Иконка**: [scripts/create_icon.sh](scripts/create_icon.sh)
- **App builder**: [scripts/create_macos_app.sh](scripts/create_macos_app.sh)
- **Очистка кэша**: [scripts/refresh_macos_app.sh](scripts/refresh_macos_app.sh)

---

**Enjoy your one-click MAgNOlia TTS! 🎙️✨**

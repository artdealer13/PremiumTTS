# 🎙️ MAgNOlia TTS v2.0.0

**Professional AI Voice Synthesis for Russian & English**
*Powered by Maksim Novihin*

A premium text-to-speech application for **Russian and English** (one language per request or optional mixed RU+EN), with Yandex SpeechKit or Sber SaluteSpeech and a modern web interface.

> **🚀 Быстрый старт:** см. **[QUICKSTART.md](QUICKSTART.md)** — как правильно запустить приложение и решить типичные проблемы.

> **Для курсовой:** см. **[КУРСОВАЯ.md](КУРСОВАЯ.md)** — полная документация: архитектура, API, установка, тестирование, ограничения, что описать в отчёте.

> 🎓 **Для студентов 2 курса:** см. **[ДЛЯ_ВТОРОГО_КУРСА.md](ДЛЯ_ВТОРОГО_КУРСА.md)** — объективная оценка: этот проект **в 10 раз сложнее** типичного для вашего уровня (129 тестов, async архитектура, API интеграция). Для 2 курса колледжа — это **выдающийся результат**! 🌟

## ✨ Features

### 🌟 Core Features
- **🇷🇺 Russian / 🇺🇸 English**: синтез в одном языке (ru-RU или en-US) — основной и самый простой режим
- **⭐ Premium Quality**: голоса и синтез через Yandex SpeechKit
- **🔁 Provider Choice**: переключение TTS-провайдера (`yandex` / `sber`) через `.env`
- **🎵 Formats**: MP3, OGG Opus, LPCM
- **🎚️ Voice Controls**: 
  - **Speed** (0.1x - 3.0x): регулировка скорости речи — от медленной (обучение) до ускоренной (аудиокниги)
  - **Emotion** (neutral/good/evil): эмоциональная окраска голоса — нейтральная, добрая или строгая интонация
- **📱 Modern UI**: тёмная тема, история файлов, статистика по сессии (БД)
- **📊 History & Stats**: история синтезов и статистика по сессии (cookie), хранятся в SQLite

### 🎯 KILLER FEATURE: Режим чтения
**Синхронная подсветка слов при озвучке — как в Яндекс.Книгах!**

- **🖍 Toggle кнопка** на главной странице рядом с "Synthesize Speech"
- **Фаза 1 (мгновенная)**: Smart-превью текста
  - RU слова — обычным цветом
  - EN термины — синим (сразу видны)
  - Live update при редактировании текста
- **Фаза 2 (после синтеза)**: Full audio-sync подсветка
  - **Word-level highlighting** — каждое слово подсвечивается точно по времени
  - **Кликни слово** → аудио перемотается к этому моменту
  - **Auto-scroll** к текущему слову
  - **Статистика**: количество слов, EN-терминов, время обработки

> 💡 **Для билингвов и обучения**: мгновенно видно где английский, где русский — ещё до озвучки.  
> 🎵 **Для аудиокниг**: слушай и следи за текстом — идеальная синхронизация!

**Технические детали:**
- Endpoint `/synthesize_v2` возвращает JSON с тайм-метками сегментов
- `HighlightPlayer` в режиме `wordLevel: true`
- Пропорциональное распределение времени внутри каждого сегмента
- Click-to-seek и интерактивный прогресс-бар

### Дополнительно
- **Mixed RU+EN** (опционально): один текст с русским и английским — два голоса, детекция по словам. Для курсовой и обычного использования **достаточно одного языка**; mixed можно не использовать (см. **DOCS.md**).
- Разбивка длинного текста, воспроизведение и скачивание, автоимена файлов, очистка старых файлов
- Горячие клавиши: Ctrl/Cmd+Enter — синтез, Escape — отмена

> 📖 **Подробно о параметрах voice:** см. [VOICE_PARAMETERS.md](VOICE_PARAMETERS.md) — использование speed/emotion, рекомендации, примеры

## 🛠️ Installation

### 🚀 Ubuntu Quick Start (Recommended)

**Для Ubuntu/Linux: до 5 минут, одна команда для постоянной установки**

#### Step 1: На Mac (один раз) — экспортируй конфигурацию

```bash
cd PremiumTTS
chmod +x scripts/make_env.sh
./scripts/make_env.sh
```

Скрипт создаст `.env` файл из `yandex_api_env.sh`. Скопируй его на Ubuntu:

```bash
# Вариант A: через SCP (если есть SSH)
scp .env username@ubuntu-ip:~/PremiumTTS/.env

# Вариант B: через USB, облако, Telegram — файл маленький (~1KB)
```

#### Step 2: На Ubuntu (один раз) — настройка

```bash
# Скопируй проект (если еще нет)
git clone <твой-репо> PremiumTTS
cd PremiumTTS

# Прекопируй .env (если через SCP не получилось — вручную добавь файл)
# или отредактируй существующий файл

# Полная автоматизированная установка
chmod +x scripts/setup_ubuntu.sh
./scripts/setup_ubuntu.sh
```

**Что `setup_ubuntu.sh` делает автоматически:**
- ✅ Устанавливает системные пакеты (Python 3, ffmpeg, build-essential)
- ✅ Создаёт virtual environment
- ✅ Устанавливает все Python зависимости
- ✅ Настраивает `.env` (с умной миграцией из старых форматов)
- ✅ Инициализирует БД
- ✅ Проверяет конфигурацию Yandex

#### Step 3: Каждый следующий раз — быстрый старт

```bash
cd PremiumTTS
./start_premium.sh
```

**Время запуска:** 1-2 сек (вместо 30-60 сек на старой версии), потому что `pip install` не повторяется, если `requirements.txt` не изменился.

📱 Браузер: **http://127.0.0.1:8084**

---

### Ubuntu Linux (Alternative: Manual)

См. **[UBUNTU_SETUP.md](UBUNTU_SETUP.md)** — пошаговая инструкция: системные пакеты, ключ, запуск.

### Method 1: Quick Start (macOS / Linux)

1. **Clone and Setup**:
   ```bash
   cd PremiumTTS
   chmod +x start_premium.sh
   # Для Ubuntu (рекомендуется один раз):
   chmod +x scripts/setup_ubuntu.sh && ./scripts/setup_ubuntu.sh
   ./start_premium.sh
   ```

2. **The script will automatically**:
   - Create virtual environment
   - Install dependencies
   - Copy service account key
   - Start the application
   - Open browser at http://127.0.0.1:8084

### Method 2: Manual Installation

1. **Create Virtual Environment**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On macOS/Linux
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r config/requirements.txt
   ```

3. **Ключ Yandex** (опционально для запуска):
   - Без ключа приложение **запустится** — интерфейс откроется, синтез покажет понятную ошибку.
   - **Вариант A:** `service_account_key.json` — скопируй промпт из **YANDEX_KEY_PROMPT.md** в Yandex GPT / ChatGPT → создай ключ → положи файл в папку проекта.
   - **Вариант B (API-ключ):** создай `yandex_api_env.sh` из шаблона `yandex_api_env.example.sh`, вставь свой API-ключ и folder_id. `start_premium.sh` загрузит их автоматически.

4. **Run Application**:
   ```bash
   python3 run_app.py
   ```

### Method 3: macOS App Bundle

1. **Build macOS Application**:
   ```bash
   ./scripts/create_macos_app.sh
   ```

2. **Launch from Applications**:
   - Open Finder → Applications
   - Double-click **MAgNOlia TTS**
   - Or drag to Dock for quick access

3. **If icon launches old version**:
   ```bash
   ./scripts/refresh_macos_app.sh
   ```

📚 **Full documentation**: [README_MACOS_APP.md](README_MACOS_APP.md)  
🔧 **Quick troubleshooting**: [MACOS_APP_QUICKFIX.md](MACOS_APP_QUICKFIX.md)

## 🎭 Voice Options

### 🇷🇺 Russian Voices

#### Standard Voices:
- **👩 Алена** - Pleasant female voice
- **👨 Филипп** - Medium-tone male voice  
- **👩 Джейн** - Energetic female voice
- **👨 Омаж** - Deep male voice
- **👨 Захар** - Calm male voice

#### ⭐ Premium Voices:
- **👩 Оксана** - High-quality premium female voice

### 🇺🇸 English Voices

#### Standard Voices:
- **👨 John** - American male voice
- **👩 Lea** - Professional female voice
- **👩 Amira** - American female voice
- **👨 Madirus** - Expressive male voice

## 🌐 Языки и режим Mixed (опционально)

**Основной сценарий:** выберите язык «Русский» или «English» и один голос — синтез стабилен и предсказуем.

**Mixed (RU+EN в одном тексте)** — опционально. Нужен только если в одном тексте чередуются русские и английские фразы и важно разное произношение. Включите переключатель «Mixed Language», выберите голос для RU и для EN. Детекция по словам, лимит 100 сегментов. **Для курсовой и простоты можно не использовать mixed** — см. **DOCS.md**.

## 🎵 Audio Formats

### MP3 (Recommended)
- **Use case**: General purpose, wide compatibility
- **Quality**: High quality with good compression
- **File size**: Moderate

### OGG Opus
- **Use case**: High compression needs
- **Quality**: Excellent quality at small file sizes
- **File size**: Small

### LPCM
- **Use case**: Maximum quality requirements
- **Quality**: Lossless, studio quality
- **File size**: Large

## ⚙️ Configuration

### Sample Rates:
- **48 kHz**: High quality (recommended)
- **16 kHz**: Standard quality (smaller files)
- **8 kHz**: Basic quality (minimum file size)

### File Naming:
- **Auto-generated**: `[LANG]_[VOICE]_[TIMESTAMP].[EXT]` (e.g. `RU_oksana_20250124_123456.mp3`)
- **Mixed language**: Files are prefixed with `MIXED_`
- Duplicate names get `_1`, `_2` suffixes automatically.

## � Using Reader Mode (Режим чтения)

**Reader Mode** — это режим синхронной подсветки текста при озвучке. Идеально для обучения, книг и билингвального контента.

### Как использовать:

1. **Включи Toggle кнопку** "📖 Режим чтения" на главной странице (рядом с "Synthesize Speech")

2. **Фаза 1 — Мгновенный превью** (появляется сразу):
   - Вводи или редактируй текст в поле ввода
   - Превью обновляется автоматически в реальном времени
   - Русские слова → обычным цветом
   - English terms → **синим** (сразу видно где английский)
   - **Статистика**: количество слов, EN-терминов

3. **Фаза 2 — Синхронизированный плеер** (после синтеза):
   - Нажми "Synthesize Speech" как обычно
   - После синтеза появится интерактивный плеер с текстом
   - **▶ Play/Pause** — запуск/пауза озвучки
   - **Подсветка слов** — каждое слово подсвечивается точно по времени звучания
   - **Click-to-seek** — кликни на любое слово → аудио перемотается к этому моменту
   - **Auto-scroll** — текст автоматически прокручивается к текущему слову
   - **Progress bar** — интерактивная полоса прогресса, можно кликнуть для перемотки

### Когда использовать:

- **📚 Аудиокниги**: слушай и следи глазами — полное погружение
- **🎓 Обучение**: видно где какой язык, легко возвращаться к нужным фразам
- **🌐 Билингвальный контент**: RU и EN термины визуально различаются
- **✍️ Проверка текста**: слушай озвучку и одновременно проверяй текст

### Технические особенности:

- **Word-level timing**: время распределяется пропорционально между словами внутри каждого сегмента
- **Live preview**: обновление превью в реальном времени без задержек
- **Smart detection**: автоматическое определение RU/EN по соотношению кириллицы/латиницы
- **Keyboard shortcuts**: Space = Play/Pause, стрелки влево/вправо = перемотка
- **Responsive**: работает на всех размерах экрана

> 💡 **Pro tip**: Используй Reader Mode для длинных текстов с терминами — мгновенно видно структуру текста!

## �🔧 Troubleshooting

### Common Issues:

#### Port Already in Use:
```bash
# Find and kill process using port 8084
lsof -ti:8084 | xargs kill -9
```

#### Missing Dependencies:
```bash
pip install --upgrade -r config/requirements.txt
```

#### Service Account / 401 Errors:
- **IAM:** Ensure `service_account_key.json` is present and has TTS role in Yandex Cloud
- **API-ключ:** Создай `yandex_api_env.sh` (см. `yandex_api_env.example.sh`), `start_premium.sh` загрузит его
- **Диагностика:** `python diagnose_yandex_401.py` — покажет этап 401 (IAM или TTS API)
- **Автотест:** `./test_tts_works.sh` — диагностика + проверка синтеза (требует `yandex_api_env.sh` или экспорт переменных)

#### Audio Processing Errors:
- Install FFmpeg: `brew install ffmpeg` (macOS)
- Check that PyDub can access FFmpeg
- Try different audio formats if one fails

#### macOS App Build Issues:
```bash
# Clean previous builds
python3 setup_macos.py --clean

# Reinstall py2app
pip uninstall py2app
pip install py2app>=0.28.6

# Try building again
python3 setup_macos.py
```

### Performance Tips:

1. **For Long Texts**:
   - Use 16 kHz sample rate for faster processing
   - Consider MP3 format for balance of quality/speed
   - Break very long texts into paragraphs

2. **For Best Quality**:
   - Use 48 kHz sample rate
   - Choose premium voices when available
   - Use LPCM format for studio-quality output

3. **For Web Deployment**:
   - Use MP3 format for browser compatibility
   - Consider 16 kHz for faster streaming
   - Enable CORS for cross-origin requests

## 🚀 Development

### 🛡️ Anti-Break Workflow (рекомендуется)

Если не хочешь проверять код вручную перед каждым push, используй встроенные guard-скрипты:

```bash
# Установить защиту один раз (pre-push hook, режим safe)
./scripts/install_git_guards.sh safe

# Установить строгий pre-push (critical scope + red tests)
./scripts/install_git_guards.sh strict

# Быстрая проверка перед работой/пушем
./scripts/safe_check.sh

# Строгий режим для критичных модулей (scope + red tests)
./scripts/strict_check.sh

# Полная проверка (включая весь тестовый набор)
./scripts/full_check.sh
```

Что они проверяют:
- `ruff check` (ошибки в коде)
- `ruff format --check` (формат)
- критичные регрессии mixed TTS
- API health тесты

`strict_check.sh` дополнительно валидирует узкий scope, если изменены `app/language_detector.py` или `app/synthesis.py`.
По умолчанию scope проверяется по `staged` файлам (практично для грязного workspace); для проверки всего дерева используй `STRICT_ENFORCE_UNSTAGED=1 ./scripts/strict_check.sh`.

После установки `install_git_guards.sh` команда `git push` автоматически запускает `safe_check.sh`.

### 🤖 Strict-режим для AI-агента (без «шага вправо/влево»)

В проект добавлены специальные файлы, чтобы агент работал строго по сценарию:

- [.github/copilot-instructions.md](.github/copilot-instructions.md) — жёсткие правила для Copilot
- [AGENTS.md](AGENTS.md) — общий регламент для любых AI-агентов
- [prompts/STRICT_AGENT_TASK_TEMPLATE.md](prompts/STRICT_AGENT_TASK_TEMPLATE.md) — шаблон запроса к агенту

Практика использования:
1. Перед задачей заполни шаблон `prompts/STRICT_AGENT_TASK_TEMPLATE.md`.
2. Явно укажи список файлов, которые можно менять.
3. Требуй в критериях готовности `./scripts/safe_check.sh`.
4. Не принимай результат, если агент вышел за scope.

### ⚙️ CI/CD без ручной боли

Проект уже настроен так, чтобы ломкие правки ловились автоматически:

- PR в `main` → запускается **Guard CI** (lint + критичные тесты mixed/API)
- Push в `main` → запускается **Guard CI + полный регресс**
- Ночью (cron) → полный регресс на всякий случай

Что сделать на GitHub один раз:

1. Открой `Settings → Branches → Add branch protection rule`
2. Выбери ветку `main`
3. Включи:
   - **Require a pull request before merging**
   - **Require status checks to pass before merging**
   - В статусах выбери минимум: `Guard (lint + critical tests)`
   - (желательно) `Full regression (all tests)`
   - **Require branches to be up to date before merging**
4. Сохрани правило

После этого “случайно сломать и залить” будет намного сложнее.

### Project Structure:
```
PremiumTTS/
├── app/
│   ├── tts_service.py            # HTTP-слой: маршруты, вызов конвейера
│   ├── synthesis.py               # Конвейер синтеза (чистая логика)
│   ├── exceptions.py              # Типизированные исключения
│   ├── constants.py               # Лимиты, допустимые значения
│   ├── config.py                  # Конфигурация
│   ├── database.py                # SQLite: история, статистика
│   ├── language_detector.py       # Детекция языков (mixed)
│   ├── voice_manager.py           # Голоса
│   ├── yandex_client.py           # Yandex API
│   ├── audio_processor.py         # Склейка аудио
│   └── text_processor.py          # Разбивка текста
├── templates/
│   └── premium_index.html         # Web interface
├── static/js/
│   └── premium-app.js             # Frontend
├── config/requirements.txt        # Dependencies
├── audio_files/                   # Generated audio
├── tts_database.db                # SQLite (created on first run)
├── start_premium.sh               # Quick start
└── README.md
```

### API Endpoints:

- `GET /` — Web interface
- `POST /synthesize_premium` — Synthesis (ru-RU, en-US or mixed)
- `GET /files` — List all audio files on server
- `GET /api/history` — User's synthesis history (by session cookie)
- `GET /api/stats` — User's stats (by session cookie)
- `GET /voices` — Voice definitions
- `GET /audio/{filename}` — Serve audio
- `DELETE /files/cleanup`, `DELETE /files/all` — Cleanup

### Contributing:

1. Fork the repository
2. Create feature branch
3. Make changes with tests
4. Submit pull request

## 📱 Usage Examples

### Basic Synthesis:
1. Select language (Russian/English)
2. Choose voice from the grid
3. Enter text
4. Click "Synthesize Speech"
5. Audio plays automatically

### Mixed (optional):
1. Enable "Mixed Language Mode", choose RU and EN voices
2. Enter text with both languages; system detects segments and merges audio

### History & files:
1. Use the file history to manage multiple files
2. Download or replay any previous synthesis
3. Files are organized by date and time

## 🔐 Security

- Service account keys are stored locally
- No text data is logged or stored permanently
- Audio files are saved locally only
- HTTPS recommended for production deployment

## 📄 License

This project is for educational and personal use. Yandex SpeechKit usage subject to Yandex Cloud terms of service.

## 📚 Документация (для курсовой)

| Файл | Назначение |
|------|------------|
| **КУРСОВАЯ.md** | **Главный документ для курсовой** — архитектура, API, установка, тестирование, ограничения, что описать в отчёте |
| **БИЗНЕС_ЛОГИКА.md** | Подробная бизнес-логика: сценарий синтеза, доменные правила, ошибки, устойчивость |
| **DOCS.md** | Архитектура, mixed (опционально), ограничения, производительность |
| **RUN_AND_TEST.md** | Запуск приложения и тестов; зависание терминала в Cursor |
| **TESTING.md** | Модули тестов, моки, как запускать |
| **YANDEX_KEY_PROMPT.md** | Промпт для получения ключа Yandex |
| **YANDEX_SETUP.md** | Устранение 401 (права, folderId, private_key) |
| **UBUNTU_SETUP.md** | Запуск на Ubuntu Linux |
| **COURSEWORK_ISSUES_AND_DEBUG.md** | Проблемы, отладка, план улучшений |

## 🆘 Support

For issues and questions:
1. Check the troubleshooting section above
2. Verify your service account configuration
3. Check the application logs for detailed error messages
4. Ensure all dependencies are properly installed

---

**Built with** ❤️ **using FastAPI, Yandex SpeechKit, and modern web technologies**
**MAgNOlia TTS v2.0.0** - *Powered by Maksim Novihin* 
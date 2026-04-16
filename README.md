# MAgNOlia TTS — Text-to-Speech Service

Professional text-to-speech application for Russian and English with Yandex SpeechKit or Sber SaluteSpeech integration.

**Core features**: Single-language synthesis (ru-RU/en-US), optional mixed-language mode, interactive reader mode with word-level synchronization, web interface with history and statistics.

**Quick links**:
- [Quick Start](#quick-start) — Setup and run in 5 minutes
- [КУРСОВАЯ.md](КУРСОВАЯ.md) — Курсовая: единая точка входа в документацию
- [РАЗДЕЛ_2_ПРАКТИЧЕСКАЯ_ЧАСТЬ.md](РАЗДЕЛ_2_ПРАКТИЧЕСКАЯ_ЧАСТЬ.md) — Раздел 2 (практическая часть): БД, архитектура, алгоритмы, UI, тесты, развёртывание
- [БИЗНЕС_ЛОГИКА.md](БИЗНЕС_ЛОГИКА.md) — Architecture and business logic

## Quick Start

```bash
git clone <your-repo> PremiumTTS
cd PremiumTTS

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt -r requirements-dev.txt
npm ci

./start_premium.sh
```

If you prefer the direct entry point instead of the wrapper script:

```bash
python3 run_app.py
```

Open the app at http://127.0.0.1:8084.

You also need one of these credential setups before synthesis will work:
- `service_account_key.json` in the project root
- or `yandex_api_env.sh` / exported `YANDEX_API_KEY` and `YANDEX_FOLDER_ID`

## Features

### Core
- **Language support**: Russian and English synthesis (separate or mixed mode)
- **Voice provider**: Yandex SpeechKit with fallback to Sber SaluteSpeech
- **Voice control**: Speed adjustment (0.1x to 3.0x), emotional tone (neutral/positive/negative)
- **Audio formats**: MP3, OGG Opus, LPCM at configurable sample rates (8/16/48 kHz)
- **Web interface**: Dark theme, file history, session statistics

### Reader Mode
Synchronized text highlighting during playback — word-by-word synchronization with audio.

Key capabilities:
- **Live preview** — instant language detection (Russian/English terms highlighted)
- **Audio sync** — each word highlights at exact playback time
- **Interactive** — click word to jump to that moment, keyboard controls (Space/arrows)
- **Auto-scroll** — text scrolls to current playback position
- **Statistics** — word count, language distribution, processing time

Use cases: audiobooks, language learning, bilingual content review.

### Additional
- **Mixed mode** (optional) — Russian and English in one text with automatic language detection
- **Text handling** — automatic chunking for long texts, configurable limits
- **File management** — auto-generated filenames, duplicate handling, cleanup
- **Keyboard shortcuts** — Ctrl/Cmd+Enter to synthesize, Escape to cancel

## Installation

### Ubuntu / Linux (Recommended)

**Setup time: 5 minutes, single automated command**

**Step 1: Export configuration from source system**

```bash
cd PremiumTTS
chmod +x scripts/make_env.sh
./scripts/make_env.sh
```

This creates `.env` file from `yandex_api_env.sh`. Copy to target system:

```bash
# Option A: Via SCP (recommended if SSH available)
scp .env username@hostname:~/PremiumTTS/.env

# Option B: USB, cloud storage, messenger — file is ~1KB
```

**Step 2: Automated setup on target system**

```bash
git clone <your-repo> PremiumTTS
cd PremiumTTS

# Copy .env if not already present
# Then run automated setup
chmod +x scripts/setup_ubuntu.sh
./scripts/setup_ubuntu.sh
```

**What setup_ubuntu.sh does:**
- Installs system packages (Python 3, ffmpeg, build-essential)
- Creates Python virtual environment
- Installs dependencies
- Configures .env with smart migration from old formats
- Initializes database
- Validates Yandex configuration

**Step 3: Subsequent runs**

```bash
cd PremiumTTS
./start_premium.sh
```

**Startup time**: 1-2 seconds (pip install skipped if requirements.txt unchanged).

**Access**: http://127.0.0.1:8084

---

### macOS / Linux (Manual)

**Option 1: Quick setup with script**

```bash
cd PremiumTTS
chmod +x start_premium.sh
./start_premium.sh
```

The script will:
- Create virtual environment if needed
- Install dependencies
- Copy service account key to working directory
- Start application
- Open browser at http://127.0.0.1:8084

**Option 2: Manual installation**

```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt -r requirements-dev.txt
npm ci

# Run application
python3 run_app.py
```

### Yandex Configuration

Three ways to provide Yandex credentials:

**Option A: Service account (recommended for production)**

1. Follow instructions in [YANDEX_KEY_PROMPT.md](YANDEX_KEY_PROMPT.md)
2. Save JSON key as `service_account_key.json` in project root
3. Application loads it automatically

**Option B: API key (for development)**

1. Copy `yandex_api_env.example.sh` to `yandex_api_env.sh`
2. Add your API key and folder ID
3. `start_premium.sh` loads it automatically

**Option C: Environment variables**

```bash
export YANDEX_API_KEY=your-key
export YANDEX_FOLDER_ID=your-folder-id
python3 run_app.py
```

**Running without credentials** — application starts normally, synthesis shows clear error message requesting configuration.

### macOS App Bundle

Build standalone macOS application:

```bash
./scripts/create_macos_app.sh
```

Then launch from Applications folder or Dock. See [README_MACOS_APP.md](README_MACOS_APP.md) for details.

## Voice Options

### Russian Voices
- **Alena** — Female voice
- **Philip** — Male voice
- **Jane** — Female voice
- **Omazh** — Male voice
- **Zakhar** — Male voice
- **Oksana** — Premium female voice

### English Voices
- **John** — Male voice (American)
- **Lea** — Female voice
- **Amira** — Female voice
- **Madirus** — Male voice

## Languages and Mixed Mode

**Recommended**: Select Russian or English and one voice — stable, predictable results.

**Mixed mode** (optional): Enable for single text with both Russian and English phrases. System automatically detects language segments and synthesizes with appropriate voices. Limited to 100 segments. For coursework and standard use, single-language mode is sufficient. See [DOCS.md](DOCS.md) for details.

## Audio Formats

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

### Sample Rates
- **48 kHz** — High quality (recommended)
- **16 kHz** — Standard quality, smaller files
- **8 kHz** — Basic quality, minimal file size

### File Naming
- **Auto-generated**: `[LANG]_[VOICE]_[TIMESTAMP].[EXT]`
  - Example: `RU_oksana_20250224_143022.mp3`
- **Mixed mode**: Files prefixed with `MIXED_`
- **Duplicates**: Automatically suffixed with `_1`, `_2`, etc.

## Reader Mode

Interactive text synchronization with audio playback — word-by-word highlighting, click-to-seek, auto-scroll.

### How to use:

1. **Enable** "Reader Mode" toggle on main page
2. **Type or edit** text — instant language detection and highlighting
3. **Click Synthesize** as usual
4. **Player opens** with synchronized word highlighting
   - Click any word to jump to that moment
   - Press Space for play/pause, arrow keys for seeking
   - Text auto-scrolls to current playback position
5. **Statistics** show word count and language distribution

### Use cases:
- **Audiobooks** — follow along perfectly synchronized
- **Language learning** — see language segments color-coded
- **Content review** — listen while checking text quality
- **Accessibility** — combined audio and visual presentation

### Technical details:
- Word-level timing with proportional time distribution
- Live preview updates in real-time
- Responsive design for all screen sizes
- Keyboard accessible (Space, arrow keys)

## Troubleshooting

### Common Issues:

#### Port Already in Use:
```bash
# Find and kill process using port 8084
lsof -ti:8084 | xargs kill -9
```

#### Missing Dependencies:
```bash
pip install --upgrade -r requirements.txt -r requirements-dev.txt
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

## Troubleshooting

### Common Issues

**Port already in use (8084)**
```bash
# Kill process using port 8084
lsof -ti:8084 | xargs kill -9
```

**Missing dependencies**
```bash
pip install --upgrade -r requirements.txt -r requirements-dev.txt
```

**Yandex authentication errors (401)**
- Verify `service_account_key.json` exists in project root
- Check that service account has TTS role in Yandex Cloud
- Or provide `yandex_api_env.sh` with API key and folder ID
- Run diagnostic: `python diagnose_yandex_401.py`

**Audio processing errors**
- Ensure FFmpeg is installed: `brew install ffmpeg` (macOS)
- Try different audio format if one fails
- Check available disk space

**macOS App issues**
```bash
pip install py2app>=0.28.6
python3 setup_macos.py
```

### Performance Tips

**For long texts:**
- Use 16 kHz sample rate
- Choose MP3 format
- Break into paragraphs

**For best quality:**
- Use 48 kHz sample rate
- Choose Oksana voice (premium)
- Use LPCM format

**For web use:**
- MP3 format for browser compatibility
- 16 kHz for faster streaming

## Development

### Code Quality

The project uses automated checks to prevent breaking changes:

```bash
# Quick check before work/commit
./scripts/safe_check.sh

# Full regression test suite
./scripts/full_check.sh

# Pytest + Vitest (полный автотест backend + JS-модулей)
npm run test:all

# Frontend smoke gate used by CI
npx vitest run tests/e2e/fileUpload.test.js tests/e2e/template.test.js --config vitest.config.js
```

Подробнее: **[docs/TESTING.md](docs/TESTING.md)** (два слоя: `pytest` и `vitest`).

Checks include:
- Code linting (ruff)
- Format validation
- Critical regression tests (mixed language, API)
- Unit test coverage for core modules

### Project Structure:
```
PremiumTTS/
├── app/
│   ├── tts_service.py            # HTTP layer: routes, request handling
│   ├── synthesis.py               # Core synthesis pipeline
│   ├── language_detector.py       # Language detection (mixed mode)
│   ├── yandex_client.py           # Yandex SpeechKit API
│   ├── sber_client.py             # Sber SaluteSpeech API (fallback)
│   ├── audio_processor.py         # Audio merging and processing
│   ├── database.py                # SQLite history and stats
│   ├── voice_manager.py           # Voice configuration
│   ├── text_processor.py          # Text chunking and normalization
│   ├── exceptions.py              # Custom exceptions
│   ├── constants.py               # Configuration constants
│   └── config.py                  # App configuration
├── tests/                         # Unit tests (129 total)
├── templates/
│   └── premium_index.html         # Web interface
├── static/
│   └── js/premium-app.js          # Frontend logic
├── scripts/                       # Automation scripts
├── requirements.txt                # Python dependencies
├── requirements-dev.txt            # Dev/test dependencies
├── audio_files/                   # Generated audio (cache)
├── tts_database.db                # SQLite database
└── start_premium.sh               # Quick start script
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
| **КУРСОВАЯ.md** | **Индекс курсовой документации** — навигация по актуальным разделам и архиву |
| **РАЗДЕЛ_2_ПРАКТИЧЕСКАЯ_ЧАСТЬ.md** | Раздел 2 курсовой (практическая часть): проектирование БД, архитектура, алгоритмы, интерфейс, тестирование, развёртывание |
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
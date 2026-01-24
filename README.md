# 🎙️ MAgNOlia TTS v2.0.0

**Professional AI Voice Synthesis for Russian & English**
*Powered by Maksim Novihin*

A premium text-to-speech application with advanced features including mixed language support, premium voices, and a beautiful modern interface inspired by ElevenLabs and Cartesia.

## ✨ Features

### 🌟 Core Features
- **🇷🇺 Russian Voices**: 6 high-quality voices including premium options
- **🇺🇸 English Voices**: 4 professional American voices
- **🌐 Mixed Language**: Automatic language detection in mixed texts
- **⭐ Premium Quality**: Enhanced voice synthesis with Yandex SpeechKit
- **🎵 Multiple Formats**: MP3, OGG Opus, LPCM support
- **📱 Modern UI**: Dark theme with premium aesthetics

### 🚀 Advanced Features
- **Smart Text Processing**: Automatic text chunking for long content
- **Real-time Preview**: Instant audio playback and download
- **File Management**: Complete history of generated files
- **Keyboard Shortcuts**: Ctrl/Cmd+Enter to synthesize, Escape to cancel
- **Error Recovery**: Robust error handling with multiple fallback methods
- **Responsive Design**: Works on desktop and mobile devices

## 🛠️ Installation

### Method 1: Quick Start (Recommended)

1. **Clone and Setup**:
   ```bash
   cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS
   chmod +x start_premium.sh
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
   python3 -m venv venv
   source venv/bin/activate  # On macOS/Linux
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r config/requirements.txt
   ```

3. **Setup Service Account**:
   - Ensure `service_account_key.json` is in the PremiumTTS directory
   - Get your Yandex Cloud service account key from the console

4. **Run Application**:
   ```bash
   python3 run_app.py
   ```

### Method 3: macOS App Bundle

1. **Build macOS Application**:
   ```bash
   python3 setup_macos.py
   ```

2. **Install Additional Requirements**:
   ```bash
   pip install py2app>=0.28.6
   ```

3. **The build will create**:
   - `dist/Premium TTS Studio.app` - Standalone macOS application
   - Optional DMG installer for distribution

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

## 🌐 Mixed Language Support

The application supports automatic language detection for texts containing both Russian and English:

```
Привет! My name is John. Меня зовут Иван. Nice to meet you!
```

### How it works:
1. **Enable Mixed Language Mode** — Toggle the switch in the interface.
2. **Choose two voices** — Select a **Russian** voice and an **English** voice (each grid shows premium options).
3. **Automatic word-level detection** — Text is split into RU/EN segments; each segment is sent to Yandex with the matching voice and `lang` (`ru-RU` / `en-US`).
4. **Native accents** — Russian segments use the Russian voice, English segments the English voice. Audio is merged into a single file.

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

## 🔧 Troubleshooting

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

#### Service Account Errors:
- Ensure `service_account_key.json` is present
- Verify the key has TTS permissions in Yandex Cloud
- Check that the folder_id is correct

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

### Project Structure:
```
PremiumTTS/
├── app/
│   ├── tts_service.py            # Main FastAPI application
│   ├── config.py                 # Configuration
│   ├── language_detector.py      # Language detection
│   ├── voice_manager.py          # Voice management
│   ├── yandex_client.py          # Yandex API client
│   ├── audio_processor.py        # Audio processing
│   └── text_processor.py         # Text processing
├── templates/
│   └── premium_index.html        # Premium web interface
├── static/
│   ├── js/
│   │   └── premium-app.js       # Frontend JavaScript
│   └── css/                     # Additional styles
├── config/
│   └── requirements.txt         # Python dependencies
├── audio_files/                 # Generated audio files
├── setup_macos.py              # macOS app builder
├── start_premium.sh            # Quick start script
└── README.md                   # This file
```

### API Endpoints:

- `GET /` - Premium web interface
- `POST /synthesize_premium` - Enhanced synthesis with mixed language
- `GET /files` - List generated audio files
- `GET /voices` - Voice information and capabilities
- `GET /audio/{filename}` - Serve audio files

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

### Mixed Language:
1. Enable "Mixed Language Mode"
2. Enter text with both languages
3. System automatically detects segments
4. Each segment uses appropriate voice

### Batch Processing:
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

## 📚 Documentation

- **RUN_AND_TEST.md** — How to run the app and tests; what to do if the terminal hangs.
- **TESTING.md** — Test modules and how to run them.
- **PROJECT_STATUS.md** — Project readiness and mixed RU/EN accents (honest assessment).
- **PERFORMANCE.md** — Performance risks, mitigations, and optional improvements.
- **NEXT_PRIORITIES.md** — What to fix next (critical vs. optional).
- **CRITICAL_PROBLEMS.md** — Critical issues and their status.
- **WEAK_POINTS.md** — Known weak points and improvements.

## 🆘 Support

For issues and questions:
1. Check the troubleshooting section above
2. Verify your service account configuration
3. Check the application logs for detailed error messages
4. Ensure all dependencies are properly installed

---

**Built with** ❤️ **using FastAPI, Yandex SpeechKit, and modern web technologies**
**MAgNOlia TTS v2.0.0** - *Powered by Maksim Novihin* 
# 🎭 Demos & Showcases

This directory contains interactive demonstrations of PremiumTTS features.

## 📋 Available Demos

### 1. Language Detection (`demo_language_detector.py`)
Shows how the language detector identifies Russian and English segments in mixed text.

**Run:**
```bash
python manage.py demo lang-detect
# or directly:
python demos/demo_language_detector.py
```

### 2. TTS Synthesis (`test_synthesis.py`)
Demonstrates text-to-speech synthesis with various voices and parameters.

**Run:**
```bash
python manage.py demo synthesis
```

### 3. Mixed Language Audio (`mixed_audio_test.py`)
Tests mixed Russian/English text synthesis with automatic language switching.

**Run:**
```bash
python manage.py demo mixed
```

### 4. Voice Parameters (`audio_test_suite.py`)
Showcases different voice parameters: speed, emotion, pitch variations.

**Run:**
```bash
python manage.py demo voice-params
```

### 5. UX Improvements (`demo_improvements.py`)
Demonstrates UI/UX enhancements: dark mode, keyboard shortcuts, accessibility.

**Run:**
```bash
python manage.py demo ux
```

### 6. Language Detection Upgrade (`test_langdetect_upgrade.py`)
Shows improvements from using Google's langdetect library vs regex.

**Run:**
```bash
python manage.py demo langdetect
```

---

## 🚀 Quick Demo

Run all demos at once:
```bash
python manage.py demo all
```

---

## 📝 Notes

- All demos require `yandex_api_env.sh` to be configured
- Audio files are generated in `audio_files/` directory
- Demos are safe to run multiple times
- Each demo is self-contained and documented

---

## 🎓 For Coursework Defense

Best demos to show during defense:
1. **Mixed Language** - Shows core feature (`demo mixed`)
2. **UX Improvements** - Shows UI polish (`demo ux`)
3. **Language Detection** - Shows technical depth (`demo lang-detect`)

**Command during defense:**
```bash
python manage.py demo mixed    # 2 seconds, WOW effect! ⚡
```

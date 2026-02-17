# 🛠️ Scripts Directory

This directory contains platform-specific and legacy scripts.

## 📁 Structure

```
scripts/
├── README.md              # This file
├── create_icon.sh         # Generate macOS app icon
├── create_macos_app.sh    # Build macOS .app bundle
├── setup_macos.py         # macOS-specific setup
└── legacy/                # Archived scripts (replaced by manage.py)
```

## 🍎 macOS Scripts (Active)

### `create_icon.sh`
Generates `.icns` icon file for macOS app from PNG image.

**Usage:**
```bash
./scripts/create_icon.sh
```

### `create_macos_app.sh`
Creates standalone macOS .app bundle for PremiumTTS.

**Usage:**
```bash
./scripts/create_macos_app.sh
```

### `setup_macos.py`
macOS-specific setup and configuration.

**Usage:**
```bash
python scripts/setup_macos.py
```

---

## 🗄️ Legacy Scripts

Scripts in `legacy/` have been **replaced by `manage.py`** CLI tool:

| Old Script | New Command |
|------------|-------------|
| `start_premium.sh` | `python manage.py dev` |
| `run_and_test.sh` | `python manage.py test` |
| `smoke_test.sh` | `python manage.py smoke` |
| `git_save.sh` | `python manage.py git-save "message"` |
| `check_security.sh` | `python manage.py check` |
| `check_status.sh` | `python manage.py info` |
| `test_*.sh` | `python manage.py demo <name>` |

**Why archived?**
- Functionality moved to unified CLI tool (`manage.py`)
- Better cross-platform compatibility
- Consistent interface for all operations
- Easier maintenance and testing

**Should I delete them?**
- Keep for reference during transition
- Can be deleted after verifying all functionality works via `manage.py`
- Git history preserves originals if needed

---

## 🚀 Modern Workflow

Instead of running individual scripts, use the unified CLI:

```bash
# Development
python manage.py dev

# Testing
python manage.py test
python manage.py smoke
python manage.py check

# Demos
python manage.py demo lang-detect
python manage.py demo all

# Git operations
python manage.py git-save "Your message"
python manage.py git-status

# Maintenance
python manage.py clean
python manage.py info
```

See `python manage.py help` for full command list.

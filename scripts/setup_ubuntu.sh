#!/usr/bin/env bash
# =============================================================================
# MAgNOlia TTS — Установка на Ubuntu (один скрипт, один раз)
#
# Использование:
#   chmod +x scripts/setup_ubuntu.sh
#   ./scripts/setup_ubuntu.sh
#
# Что делает:
#   1. Устанавливает системные пакеты (python3, ffmpeg и др.)
#   2. Создаёт виртуальное окружение .venv
#   3. Устанавливает Python зависимости
#   4. Настраивает .env (ключи Yandex API)
#      - если .env уже есть — пропускает
#      - если есть yandex_api_env.sh — мигрирует автоматически
#      - иначе — интерактивный ввод
#   5. Создаёт нужные директории
#   6. Делает скрипты исполняемыми
# =============================================================================
set -euo pipefail

# ── Цвета ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BLUE='\033[0;34m'; CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

info()    { echo -e "${CYAN}[INFO]${NC} $*"; }
ok()      { echo -e "${GREEN}[OK]${NC}   $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC} $*"; }
error()   { echo -e "${RED}[ERR]${NC}  $*" >&2; }
section() { echo -e "\n${BOLD}${BLUE}━━━ $* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"; }

# ── Корневая директория проекта ───────────────────────────────────────────────
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
info "Директория проекта: $ROOT_DIR"

# ── Шаг 1: Системные пакеты ──────────────────────────────────────────────────
section "1/5  Системные пакеты"

if [[ "$(id -u)" -eq 0 ]]; then
    SUDO=""
else
    SUDO="sudo"
fi

if ! command -v apt >/dev/null 2>&1; then
    warn "apt не найден — пропускаю установку системных пакетов (не Ubuntu?)"
else
    info "Обновление списка пакетов..."
    $SUDO apt-get update -qq

    PKGS=(python3 python3-venv python3-pip ffmpeg git curl build-essential libffi-dev libssl-dev)
    MISSING=()
    for pkg in "${PKGS[@]}"; do
        dpkg -s "$pkg" &>/dev/null || MISSING+=("$pkg")
    done

    if [[ ${#MISSING[@]} -gt 0 ]]; then
        info "Устанавливаю: ${MISSING[*]}"
        $SUDO apt-get install -y -qq "${MISSING[@]}"
        ok "Системные пакеты установлены"
    else
        ok "Все системные пакеты уже есть"
    fi
fi

# ── Шаг 2: Виртуальное окружение ─────────────────────────────────────────────
section "2/5  Python venv"

PYTHON_BIN="python3"
# Предпочитаем python3.11 / 3.12 если есть
for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        PYTHON_BIN="$candidate"
        break
    fi
done
PYTHON_VERSION=$($PYTHON_BIN --version 2>&1)
info "Используется: $PYTHON_BIN ($PYTHON_VERSION)"

if [[ ! -d ".venv" ]]; then
    info "Создаю .venv..."
    "$PYTHON_BIN" -m venv .venv
    ok ".venv создан"
else
    ok ".venv уже существует"
fi

# shellcheck source=/dev/null
source .venv/bin/activate

# ── Шаг 3: Python зависимости ────────────────────────────────────────────────
section "3/5  Python зависимости"

# Проверяем не устарели ли зависимости (через маркер)
MARKER=".venv/.deps_installed"
REQ_HASH=$(md5sum config/requirements.txt 2>/dev/null | cut -d' ' -f1 || echo "none")
PREV_HASH=$(cat "$MARKER" 2>/dev/null || echo "")

if [[ "$REQ_HASH" == "$PREV_HASH" ]]; then
    ok "Зависимости актуальны (requirements.txt не изменился)"
else
    info "Устанавливаю/обновляю зависимости..."
    python -m pip install --upgrade pip setuptools wheel -q
    python -m pip install -r config/requirements.txt -q
    echo "$REQ_HASH" > "$MARKER"
    ok "Зависимости установлены"
fi

# ── Шаг 4: Настройка .env ────────────────────────────────────────────────────
section "4/5  Конфигурация (.env)"

_write_env() {
    local api_key="$1"
    local folder_id="$2"
    local secret_key
    secret_key=$(python3 -c "import secrets; print(secrets.token_hex(32))" 2>/dev/null || echo "$(date +%s)-change-this-in-production")

    cat > .env <<EOF
# =============================================================================
# MAgNOlia TTS — конфигурация
# Сгенерировано: $(date)
# =============================================================================

# ── Yandex Cloud API ──────────────────────────────────────────────────────────
YANDEX_API_KEY=${api_key}
YANDEX_FOLDER_ID=${folder_id}

# ── Сервер ────────────────────────────────────────────────────────────────────
HOST=127.0.0.1
PORT=8084
ENVIRONMENT=development
DEBUG=false

# ── Логи ──────────────────────────────────────────────────────────────────────
LOG_LEVEL=INFO

# ── Аудио ─────────────────────────────────────────────────────────────────────
AUDIO_FILES_DIR=audio_files
DEFAULT_FORMAT=mp3
DEFAULT_SAMPLE_RATE=48000

# ── База данных ────────────────────────────────────────────────────────────────
DATABASE_URL=sqlite:///./tts_database.db

# ── Безопасность ──────────────────────────────────────────────────────────────
SECRET_KEY=${secret_key}
CORS_ORIGINS=http://localhost:8084,http://127.0.0.1:8084

# ── Производительность ────────────────────────────────────────────────────────
CACHE_TTL=3600
REQUEST_TIMEOUT=60
MAX_CONCURRENT_REQUESTS=10
EOF
    ok ".env создан"
}

if [[ -f ".env" ]]; then
    # Проверяем что ключи реально заполнены
    if grep -qE "^YANDEX_API_KEY=.{10,}" .env && grep -qE "^YANDEX_FOLDER_ID=.{5,}" .env; then
        ok ".env уже настроен — пропускаю"
    else
        warn ".env существует но ключи пустые/заготовочные"
        echo -e "${YELLOW}Хочешь заполнить ключи сейчас? [y/N]:${NC} \c"
        read -r answer < /dev/tty
        if [[ "${answer,,}" == "y" ]]; then
            rm .env
            _configure_keys
        fi
    fi

elif [[ -f "yandex_api_env.sh" ]]; then
    info "Найден yandex_api_env.sh — мигрирую ключи в .env автоматически"
    # shellcheck source=/dev/null
    set +u
    source yandex_api_env.sh
    set -u
    if [[ -z "${YANDEX_API_KEY:-}" ]] || [[ -z "${YANDEX_FOLDER_ID:-}" ]]; then
        warn "yandex_api_env.sh не содержит ключей — перехожу к ручному вводу"
        _configure_keys
    else
        _write_env "$YANDEX_API_KEY" "$YANDEX_FOLDER_ID"
        info "Ключи перенесены из yandex_api_env.sh → .env"
    fi

else
    # Интерактивный ввод
    echo ""
    echo -e "${BOLD}Введите ключи Yandex Cloud SpeechKit:${NC}"
    echo -e "  Где взять: ${CYAN}https://console.yandex.cloud/${NC}"
    echo -e "  Инструкция: ${CYAN}YANDEX_SETUP.md${NC}"
    echo ""

    while true; do
        echo -en "${YELLOW}YANDEX_API_KEY${NC} (начинается с AQVN...): "
        read -r YANDEX_API_KEY < /dev/tty
        if [[ ${#YANDEX_API_KEY} -gt 10 ]]; then break; fi
        warn "Ключ слишком короткий, попробуй снова"
    done

    while true; do
        echo -en "${YELLOW}YANDEX_FOLDER_ID${NC} (b1g...): "
        read -r YANDEX_FOLDER_ID < /dev/tty
        if [[ ${#YANDEX_FOLDER_ID} -gt 5 ]]; then break; fi
        warn "Folder ID слишком короткий, попробуй снова"
    done

    _write_env "$YANDEX_API_KEY" "$YANDEX_FOLDER_ID"
fi

# ── Шаг 5: Директории и права ────────────────────────────────────────────────
section "5/5  Директории и права"

mkdir -p audio_files logs
chmod +x start_premium.sh scripts/setup_ubuntu.sh 2>/dev/null || true
ok "audio_files/, logs/ созданы"

# ── Проверка запуска ──────────────────────────────────────────────────────────
section "Проверка"

info "Тест импорта приложения..."
if python -c "from app.settings import settings; assert settings.yandex_api_key, 'API key пустой!'" 2>&1; then
    ok "Конфигурация загружается корректно"
else
    error "Ошибка загрузки конфигурации. Проверь .env"
    exit 1
fi

# ── Итог ─────────────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}${BOLD}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}${BOLD}║  ✅  MAgNOlia TTS готов к запуску!               ║${NC}"
echo -e "${GREEN}${BOLD}╚══════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  Запуск:     ${BOLD}./start_premium.sh${NC}"
echo -e "  Браузер:    ${CYAN}http://127.0.0.1:8084${NC}"
echo ""
echo -e "  ${YELLOW}Следующие разы — только: ./start_premium.sh${NC}"
echo -e "  (setup больше не нужен)"
echo ""

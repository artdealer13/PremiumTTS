#!/usr/bin/env bash
set -euo pipefail

echo "Проверка окружения для Magnolia Studio (PremiumTTS)"

check_cmd() {
  cmd="$1"
  if command -v "$cmd" >/dev/null 2>&1; then
    printf "%-20s: OK (%s)\n" "$cmd" "$(command -v $cmd)"
  else
    printf "%-20s: MISSING\n" "$cmd"
  fi
}

check_python() {
  req_major=3
  req_minor=10
  py=$(command -v python || command -v python3 || true)
  if [ -z "$py" ]; then
    echo "Python not found in PATH"
    return 1
  fi
  ver=$($py -c 'import sys; print("%d.%d"%(sys.version_info.major, sys.version_info.minor))')
  echo "Python: $py (detected $ver)"
  major=$(echo "$ver" | cut -d. -f1)
  minor=$(echo "$ver" | cut -d. -f2)
  if [ "$major" -lt "$req_major" ] || { [ "$major" -eq "$req_major" ] && [ "$minor" -lt "$req_minor" ]; }; then
    echo "Warning: recommended Python >= ${req_major}.${req_minor}"
  fi
}

echo
check_python
echo
check_cmd ffmpeg
check_cmd psql
check_cmd curl

echo
echo "Проверка виртуального окружения (рекомендуется):"
if [ -n "${VIRTUAL_ENV-}" ]; then
  echo "VIRTUAL_ENV: $VIRTUAL_ENV"
else
  echo "VIRTUAL_ENV не обнаружено — рекомендуется активировать .venv" 
fi

echo
echo "Проверка обязательных переменных окружения (пример .env):"
missing=0
for var in YANDEX_API_KEY YANDEX_FOLDER_ID DATABASE_URL; do
  if [ -z "${!var-}" ]; then
    echo "$var: MISSING"
    missing=1
  else
    echo "$var: OK"
  fi
done

if [ "$missing" -ne 0 ]; then
  echo
  echo "Некоторые переменные не заданы — создайте .env на основе .env.example и заполните ключи." 
fi

echo
echo "Запуск быстрых unit-тестов (если установлен pytest)"
if command -v pytest >/dev/null 2>&1; then
  echo "pytest найден — выполняю tests/test_unit.py (быстро)"
  pytest -q tests/test_unit.py || echo "Тесты завершились с ошибкой"
else
  echo "pytest не найден — установите зависимости: pip install -r requirements.txt"
fi

echo
echo "Проверка завершена."

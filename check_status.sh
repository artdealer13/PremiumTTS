#!/bin/bash
# Быстрая проверка состояния проекта

echo "🔍 Проверка проекта синтеза речи..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# 1. Проверка зависимостей
echo "1️⃣  Проверка Python зависимостей..."
python -c "import pydub; print('   ✅ pydub установлен')" 2>/dev/null || echo "   ❌ pydub НЕ установлен - выполните: pip install pydub"
python -c "import httpx; print('   ✅ httpx установлен')" 2>/dev/null || echo "   ❌ httpx НЕ установлен - выполните: pip install httpx"
python -c "import fastapi; print('   ✅ FastAPI установлен')" 2>/dev/null || echo "   ❌ FastAPI НЕ установлен - выполните: pip install -r config/requirements.txt"
echo ""

# 2. Проверка файлов конфигурации
echo "2️⃣  Проверка конфигурации..."
if [ -f "service_account_key.json" ]; then
    echo "   ✅ service_account_key.json найден"
else
    echo "   ⚠️  service_account_key.json не найден (можно использовать YANDEX_API_KEY)"
fi
echo ""

# 3. Проверка тестов
echo "3️⃣  Запуск тестов (быстро)..."
python -m pytest tests/ -q --tb=no 2>&1 | tail -3
echo ""

# 4. Проверка импорта
echo "4️⃣  Проверка импорта приложения..."
python -c "from app.tts_service import TTSService; print('   ✅ Приложение импортируется без ошибок')" 2>/dev/null || echo "   ❌ Ошибка импорта приложения"
echo ""

# 5. Диагностика Yandex
echo "5️⃣  Проверка доступа к Yandex SpeechKit..."
echo "   Запуск диагностики..."
python diagnose_yandex_401.py 2>&1 | grep -E "(✓|❌|TTS API error)" | head -10
echo ""

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📋 СЛЕДУЮЩИЕ ШАГИ:"
echo ""
echo "Если видите ошибку 401 от Yandex:"
echo "  → Прочитайте: FIX_401_БЫСТРО.md"
echo "  → Или выполните: ./fix_yandex_permissions.sh"
echo ""
echo "Для тестового синтеза:"
echo "  → python test_synthesis.py"
echo ""
echo "Для запуска приложения:"
echo "  → ./start_premium.sh"
echo "  → Откройте: http://localhost:8000"
echo ""

# 🚀 Быстрый старт PremiumTTS

## ✅ Правильный способ запуска

### Вариант 1: Через start_premium.sh (рекомендуется)

```bash
./start_premium.sh
```

Этот скрипт автоматически:
- Активирует виртуальное окружение
- Загружает переменные окружения из `yandex_api_env.sh`
- Запускает приложение

### Вариант 2: Вручную

```bash
# 1. Активировать виртуальное окружение
source .venv/bin/activate

# 2. Загрузить переменные окружения
source yandex_api_env.sh

# 3. Запустить приложение
python run_app.py
```

### Вариант 3: Через macOS приложение

```bash
# Открыть через иконку в Applications
open "$HOME/Applications/MAgNOlia TTS.app"

# Или через терминал
./open_app.sh
```

---

## ❌ Частые проблемы

### "No chunks could be processed successfully"

**Симптом**: При попытке синтеза получаете ошибку "No chunks could be processed successfully"

**Причина**: Не загружены переменные окружения `YANDEX_API_KEY` и `YANDEX_FOLDER_ID`

**Решение**:
```bash
# Остановить приложение
pkill -f "python.*run_app.py"

# Загрузить переменные
source yandex_api_env.sh

# Перезапустить приложение
python run_app.py
```

**Проверка переменных окружения**:
```bash
echo "YANDEX_API_KEY: ${YANDEX_API_KEY:0:20}..."
echo "YANDEX_FOLDER_ID: $YANDEX_FOLDER_ID"
```

Должно показать значения, а не пустые строки.

### "TTS API error 401: UNAUTHORIZED"

**Симптом**: В логах ошибка `TTS API error 401: The token is invalid`

**Причина**: То же самое - не загружены переменные окружения

**Решение**: См. выше

### Приложение не запускается

**Решение**:
```bash
# Проверить что виртуальное окружение активно
which python
# Должно показать: /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS/.venv/bin/python

# Проверить зависимости
pip install -r config/requirements.txt

# Проверить логи
tail -50 logs/premium_tts.log
```

---

## 🔍 Проверка работоспособности

### 1. Приложение запущено?

```bash
curl -s http://127.0.0.1:8084/ | head -5
```

Должно вернуть HTML страницу.

### 2. API работает?

```bash
curl -s http://127.0.0.1:8084/api/health
```

Должно вернуть JSON с status "ok".

### 3. Переменные окружения загружены?

```bash
echo $YANDEX_API_KEY | wc -c
```

Должно вернуть число > 50 (длина ключа).

---

## 📚 Дополнительная информация

- **Основная документация**: [README.md](README.md)
- **macOS приложение**: [README_MACOS_APP.md](README_MACOS_APP.md)
- **Проблемы с macOS иконкой**: [MACOS_APP_QUICKFIX.md](MACOS_APP_QUICKFIX.md)
- **Настройка Yandex API**: [YANDEX_SETUP.md](YANDEX_SETUP.md)
- **Архитектурные правила**: [AGENTS.md](AGENTS.md)

---

## 💡 Совет

Всегда используйте `./start_premium.sh` для запуска — это защитит от проблем с переменными окружения!

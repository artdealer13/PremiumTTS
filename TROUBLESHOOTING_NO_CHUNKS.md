# 🔑 Решение ошибки "No chunks could be processed successfully"

## Причина

Ошибка возникает когда **YANDEX_API_KEY** не загружен в текущую сессию терминала.

В логах видно:
```
ERROR - TTS API error 401: UNAUTHORIZED - The token is invalid
ERROR - No audio chunks generated
```

## ✅ Решение

### Вариант 1: Через скрипт (рекомендуется)

```bash
./start_premium.sh
```

Скрипт автоматически:
- Активирует виртуальное окружение
- Загружает `yandex_api_env.sh`
- Запускает приложение

### Вариант 2: Вручную

```bash
# 1. Активировать venv
source .venv/bin/activate

# 2. Загрузить API ключи
source yandex_api_env.sh

# 3. Запустить приложение
python run_app.py
```

### Вариант 3: Через macOS приложение

```bash
# Приложение автоматически загружает переменные окружения
open "$HOME/Applications/MAgNOlia TTS.app"
```

## 🔍 Проверка

Убедитесь что ключ загружен:

```bash
echo $YANDEX_API_KEY | cut -c1-20
```

Должно показать первые 20 символов ключа (например: `AQVN2sSjcpeY7lXFXQ-y`)

## 🚫 НЕ делайте так:

```bash
# ❌ НЕПРАВИЛЬНО - переменные окружения не загружены
source .venv/bin/activate
python run_app.py
```

## 📚 См. также

- [README.md](README.md) — основная документация
- [YANDEX_SETUP.md](YANDEX_SETUP.md) — настройка Yandex API
- [yandex_api_env.example.sh](yandex_api_env.example.sh) — пример конфигурации

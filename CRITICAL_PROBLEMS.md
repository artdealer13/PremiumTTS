# Критические проблемы проекта

## ✅ Уже исправлено

### 1. Async/sync — решено (httpx)

- **Было**: `requests` в async-коде, блокировка event loop.
- **Стало**: **httpx** (async). `yandex_client` полностью async: `get_iam_token`, `synthesize`, `close`. TTS не блокирует цикл.
- **Аудио**: `pydub` в `run_in_executor` — тяжёлая работа вынесена в отдельные потоки.

### 2. Тесты

- **test_dependencies**: PyJWT vs python-jose, httpx, pydub, FastAPI.
- **test_yandex_client**: кэш токена, таймауты, async-моки (timeout, empty, 5xx, ok).
- **test_api**: GET `/`, `/voices`, `/files`; POST `/synthesize_premium` (мок); DELETE cleanup/all; mixed с двумя голосами.
- **test_mixed_language**: качество сегментации RU/EN (границы, нет ложных языков, склейка). См. `tests/test_mixed_language.py`.

---

## ⚠️ Остаётся важным

### 1. Производительность

- **Риск**: очень много сегментов в mixed → много вызовов TTS, долгий синтез.
- **Сделано**: лимит **100 сегментов** в mixed (400 при превышении), батчи по 5, таймауты, лимит соединений. Подробнее — **`PERFORMANCE.md`**.
- **Рекомендация**: при необходимости — вынести лимит/батч в конфиг, логировать время синтеза/склейки.

### 2. Устаревшие версии

- FastAPI 0.104.1, uvicorn 0.24.0. Обновлять **осторожно**, с тестами. См. `config/requirements.txt` (TODO).

### 3. Тесты микса

- **Есть**: сегментация (см. `test_mixed_language`).
- **Нет**: проверка «какой голос на какой сегмент» (мок `synthesize` с записью вызовов). В планах — см. **`NEXT_PRIORITIES.md`**.

---

## 📊 Приоритеты

1. ~~Async (httpx)~~ ✅  
2. ~~Базовые тесты (deps, api, yandex, mixed-сегментация)~~ ✅  
3. **Критично**: лимит сегментов в mixed ✅, мониторить производительность на длинных микстах.  
4. **Желательно**: тест voice-per-segment, конфигурируемый батч, логи времени.  
5. **Не срочно**: обновление fastapi/uvicorn, rate limit.

Подробный план — **`NEXT_PRIORITIES.md`**, риски производительности — **`PERFORMANCE.md`**.

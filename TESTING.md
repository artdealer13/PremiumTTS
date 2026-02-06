# Тестирование проекта

## Запуск тестов

```bash
# Через скрипт (рекомендуется, использует venv)
./run_and_test.sh

# Или вручную
source .venv/bin/activate   # или venv / ../venv
pip install -r config/requirements.txt
python -m pytest tests/ -v --tb=short
```

Через unittest:
```bash
python -m unittest discover tests -v
```

**Терминал в Cursor может зависать** — запускайте в Terminal.app (см. RUN_AND_TEST.md).

## Модули с тестами

| Файл | Описание |
|------|----------|
| **test_dependencies** | PyJWT (не jose), httpx, pydub, FastAPI; `test_no_python_jose` — сканирование `app/*.py`, проверка `jwt` |
| **test_yandex_client** | Кэш токена, таймауты, httpx; async-тесты с моками: timeout, empty, 5xx, успешный синтез |
| **test_api** | API с моками: GET `/`, `/voices`, `/files`, `/api/history`, `/api/stats`; POST `/synthesize_premium` (ru-RU, mixed); DELETE cleanup/all; валидация; лимит 100 сегментов; EN голоса john/lea |
| **test_synthesis** | **SynthesisPipeline**: успешный run, ValidationError (пустой текст, длинный текст, неверный формат), mixed → language_detector, >100 сегментов |
| **test_exceptions** | Типизированные исключения: http_status, user_message |
| **test_constants** | Константы: TEXT_MAX_LENGTH, SEGMENT_LIMIT_MIXED, VALID_FORMATS, SYNTHESIS_BATCH_SIZE |
| **test_database** | SQLite: init, get_or_create_user, save_audio_file, log_synthesis, get_user_files, get_user_stats (временная БД) |
| **test_mixed_language** | Сегментация RU/EN (границы, склейка) — опциональный режим mixed |
| **test_language_detector** | RU/EN, микс, типичные слова |
| **test_voice_manager** | Голоса, структура |
| **test_text_processor** | Разбивка текста |
| **test_timeouts** | httpx-таймауты, TimeoutException |
| **test_logging** | Файловое логирование, ротация |

## Важно

- **test_api** мокает `Config._load_service_account` и `app.yandex_client.YandexClient` — реальный `service_account_key.json` не нужен, Yandex API не вызывается. **Патч на `app.yandex_client.YandexClient`** (не на tts_service) — чтобы мок применялся до загрузки tts_service.
- **test_api** использует `httpx.AsyncClient` + `ASGITransport` — тесты асинхронные, обёрнуты в `asyncio.run()`.
- **test_synthesis** мокает yandex_client, audio_processor, voice_manager, language_detector — тестирует конвейер синтеза изолированно.
- Async-тесты в **test_yandex_client** выполняются через `asyncio.run()` + `AsyncMock`.

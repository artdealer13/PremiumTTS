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

## Модули с тестами

| Файл | Описание |
|------|----------|
| **test_dependencies** | PyJWT (не jose), httpx, pydub, FastAPI; `test_no_python_jose` — сканирование `app/*.py`, проверка `jwt` |
| **test_yandex_client** | Кэш токена, таймауты, httpx; async-тесты с моками: timeout, empty, 5xx, успешный синтез |
| **test_api** | **API с моками**: GET `/`, `/voices`, `/files`; POST `/synthesize_premium` (в т.ч. mixed); DELETE cleanup/all; валидация; лимит 100 сегментов в mixed (400) |
| **test_mixed_language** | **Качество микса RU/EN**: границы сегментов, нет ложных языков, склейка соседних |
| **test_language_detector** | RU/EN, микс, типичные слова, заимствования |
| **test_voice_manager** | Голоса, структура |
| **test_text_processor** | Разбивка текста |
| **test_timeouts** | httpx-таймауты, `TimeoutException` |
| **test_logging** | Файловое логирование, ротация |

## Важно

- **test_api** мокает `Config._load_service_account` и `YandexClient` — реальный `service_account_key.json` не нужен, Yandex API не вызывается.
- Async-тесты в **test_yandex_client** выполняются через `asyncio.run()` + `AsyncMock`.

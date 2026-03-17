# Real API Testing Guide (Yandex)

Цель: заранее ловить проблемы авторизации/доступа к провайдеру (`401`, неверный header, недоступный API), не ломая обычный CI и быстрые проверки.

## Почему обычных unit-тестов недостаточно

Моки проверяют только вашу логику кода. Они не поймают:
- просроченные/невалидные ключи;
- неверный `YANDEX_API_KEY_HEADER` (`Bearer` vs `Api-Key`);
- ограничения/изменения на стороне внешнего API;
- сетевые проблемы и реальные таймауты.

## Что добавлено

- Файл: `tests/test_real_api_smoke.py`
- Тип: opt-in smoke тест с реальным вызовом Yandex API
- По умолчанию: `SKIP` (чтобы не ломать локальные и CI-прогоны)

## Запуск real smoke теста

1. Убедитесь, что в окружении/`.env` есть:
   - `YANDEX_API_KEY`
   - `YANDEX_FOLDER_ID`

2. Включите real тесты явно:

```bash
source .venv/bin/activate
RUN_REAL_API_TESTS=1 pytest -q tests/test_real_api_smoke.py
```

3. Если видите `401`, попробуйте другой тип заголовка:

```bash
source .venv/bin/activate
YANDEX_API_KEY_HEADER=Api-Key RUN_REAL_API_TESTS=1 pytest -q tests/test_real_api_smoke.py
```

## Рекомендуемый регламент перед демо/защитой

1. `./scripts/safe_check.sh`  
   Базовая стабильность кода и регрессии.
2. `RUN_REAL_API_TESTS=1 pytest -q tests/test_real_api_smoke.py`  
   Проверка живой авторизации и реального синтеза.
3. При `401` сразу проверить:
   - правильность `YANDEX_API_KEY` и `YANDEX_FOLDER_ID`;
   - `YANDEX_API_KEY_HEADER` (`Bearer`/`Api-Key`);
   - права в Yandex Cloud для SpeechKit.

## Важные правила

- Не включайте real API smoke в обычный CI pipeline без отдельного секретного окружения.
- Не храните ключи в репозитории.
- Real smoke тест должен быть коротким и дешёвым (минимальный текст, один запрос).

## Компромисс для курсовой

- Основные автотесты (моки) дают стабильность и воспроизводимость.
- 1 real smoke тест даёт уверенность, что "живой" API не отвалился.
- Вместе это снижает риск провала демонстрации из-за внешнего сервиса.

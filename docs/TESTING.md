# Тестирование PremiumTTS / Magnolia TTS

## Два слоя (не смешивать)

| Слой | Инструмент | Что проверяет |
|------|------------|----------------|
| **Backend** | `pytest` | API, синтез, БД, маршруты (`tests/*.py`) |
| **Frontend (JS)** | `vitest` + jsdom | Модули `static/js`, загрузка файла (`tests/js/`, `tests/e2e/`) |

Количество тестов в `pytest` велико; **Vitest** — небольшой набор, но он должен быть зелёным до добавления новых фич в JS.

## Команды

Из корня репозитория:

```bash
# Только Python (основной регресс)
python -m pytest tests/ -q --tb=short

# Только JS (npm script)
npm test

# Всё подряд (CI-лайт локально)
npm run test:all
```

## Правило разработки

**Ни одной новой фичи**, пока `npm run test:all` не проходит без ошибок.

## Если «зависает» Vitest

- Запускайте в **внешнем терминале** (Terminal.app / iTerm), не в встроенной консоли IDE — см. также `docs/archive/RUN_AND_TEST.md`.
- В `vitest.config.js` заданы `fileParallelism: false` и `maxConcurrency: 1`, чтобы уменьшить зависания на macOS.

## Pytest и мок Yandex (MP3)

Тесты API с моком `YandexClient` должны отдавать **декодируемый MP3**: пайплайн вызывает `audio_processor` + FFmpeg/pydub при склейке сегментов. «Заглушка» из нескольких байт без валидных MPEG-кадров ломается на новых FFmpeg (ошибка вроде `Failed to find two consecutive MPEG audio frames`). В `tests/test_api.py` мок строится через `AudioSegment.silent(...).export(...)` — нужны **ffmpeg** и рабочий pydub в окружении тестов.

## Типичные причины рассинхрона тестов и кода

1. **HTML/бренд** — ассерты на точную строку в разметке (например, старый регистр бренда) ломаются при смене шаблона. Предпочитайте проверять стабильные маркеры: `id`, `data-*`, или одно согласованное имя бренда с шаблоном.
2. **Дублирование логики** — e2e-jsdom в `fileUpload.test.js` копирует `setupUploadHandlers`; при смене `app.js` обновляйте тест или вынесите общую функцию в модуль.

## Покрытие backend

В `pytest.ini` / `pyproject.toml` включён `--cov=app` и отчёт в `coverage.xml`. **Порог 60%** задан только в **CI** (`--cov-fail-under=60` в `.github/workflows/ci.yml`), а не в `tool.coverage.report`, иначе при запуске **одного файла** или **одного теста** общий процент падает и pytest завершится ошибкой «Required test coverage … not reached».

Локально точечный прогон без отчёта coverage: `pytest path/to/test.py --no-cov`.

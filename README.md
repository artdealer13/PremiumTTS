# Magnolia Studio — Курсовая Работа

**Тема:** разработка веб-приложения для синтеза речи с системой управления аудиофайлами.

Magnolia Studio — минималистичное веб-приложение для подготовки текста и синтеза речи через Yandex SpeechKit. Пользователь вводит текст, приложение подготавливает его для озвучки, отправляет запрос в SpeechKit, сохраняет MP3-файл и добавляет результат в историю.

## Что Реализовано

- Ввод текста вручную и загрузка `.txt`-файла.
- Готовые демо-фразы для защиты.
- Выбор проверенных голосов: `Лера` и `Александр`.
- Выбор роли речи и скорости.
- Предварительная подготовка текста: сокращения, числа, проценты, единицы измерения, мягкие паузы и небольшой словарь ударений.
- Интеграция с Yandex SpeechKit v3.
- Сохранение MP3-файлов в `static/audio`.
- История синтезов, поиск, удаление и экспорт CSV.
- Статистика и служебная панель диагностики.
- Автоматизированные тесты.

## Технологии

- Python
- FastAPI
- Jinja2
- HTMX
- SQLite
- httpx
- Yandex SpeechKit v3
- ffmpeg
- pytest

## Быстрый Запуск

1. Создать виртуальное окружение:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Установить зависимости:

```bash
pip install -r requirements.txt
```

3. Создать `.env`:

```bash
cp .env.example .env
```

4. Заполнить ключи:

```env
YANDEX_API_KEY=your_key_here
YANDEX_FOLDER_ID=your_folder_id_here
```

5. Запустить приложение:

```bash
./.venv/bin/uvicorn app.main:app --reload
```

Открыть:

```text
http://127.0.0.1:8000
```

## Проверка Перед Демонстрацией

```bash
bash scripts/check_system.sh
./.venv/bin/python -m pytest tests/test_synthesis_quality.py tests/test_unit.py tests/test_integration.py tests/test_database.py -q
./.venv/bin/python scripts/test_speechkit_v3.py --probe
```

Если probe возвращает `405 Method Not Allowed`, это нормально: сеть до SpeechKit работает, а endpoint ожидает POST-запрос.

## Основные Файлы

| Файл | Назначение |
|------|------------|
| `app/main.py` | Основные маршруты, синтез, сохранение результата |
| `app/synthesis_quality.py` | Подготовка текста, стиль и скорость |
| `app/yandex_client.py` | Интеграция с Yandex SpeechKit |
| `app/database.py` | SQLite, история и журнал операций |
| `templates/index.html` | Главная страница |
| `templates/history.html` | История аудио |
| `templates/stats.html` | Статистика |
| `templates/setup.html` | Настройки ключей |
| `tests/` | Автоматизированные тесты |

## Документация Для Курсовой

Основная документация находится в папке `docs`:

- `docs/COURSEWORK_00_INDEX.md`
- `docs/COURSEWORK_01_INTRODUCTION.md`
- `docs/COURSEWORK_02_PRODUCT_ANALYSIS.md`
- `docs/COURSEWORK_03_REQUIREMENTS.md`
- `docs/COURSEWORK_04_ARCHITECTURE.md`
- `docs/COURSEWORK_05_DATABASE_MODEL.md`
- `docs/COURSEWORK_06_SYNTHESIS_PIPELINE.md`
- `docs/COURSEWORK_07_TESTING_DEPLOYMENT.md`
- `docs/COURSEWORK_08_DEFENSE_SCRIPT.md`

Дополнительно:

- `docs/SYNTHESIS_QUALITY_GUIDE.md` — подробнее про улучшение качества синтеза.
- `docs/YANDEX_SPEECHKIT_V3.md` — технические заметки по SpeechKit v3.

## Ограничения

В текущей стабильной версии нет пользовательских аккаунтов, полноценного автоматического определения языка, переключения голосов между языковыми сегментами и LLM/GPT-режима. Эти функции можно рассматривать как перспективы развития, но не как реализованную часть проекта.

## Формулировка Для Защиты

> Magnolia Studio — учебное веб-приложение для подготовки текста и синтеза речи через Yandex SpeechKit. Оно скрывает сложность облачного API, улучшает текст перед озвучкой, сохраняет MP3-файлы и ведёт историю синтезов.

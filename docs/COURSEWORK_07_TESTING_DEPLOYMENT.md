# Тестирование И Развёртывание

## Цель Тестирования

Тестирование нужно, чтобы убедиться, что основные модули приложения работают корректно без обязательного обращения к реальному Yandex SpeechKit в каждом тесте.

Проверяются:

- подготовка текста;
- разбиение длинного текста;
- валидация голоса и роли;
- формирование запроса к SpeechKit;
- обработка NDJSON-ответа;
- маршруты FastAPI;
- работа с SQLite;
- сохранение и получение истории.

## Виды Тестов

### Unit-Тесты

Unit-тесты проверяют отдельные функции:

- `preprocess_text_for_tts()`;
- `analyze_text_context()`;
- `recommend_style()`;
- `recommend_speed()`;
- `_chunk_text()`;
- `_build_speechkit_payload()`;
- `collect_audio_from_ndjson()`.

Пример запуска:

```bash
./.venv/bin/python -m pytest tests/test_synthesis_quality.py tests/test_unit.py -q
```

### Интеграционные Тесты

Интеграционные тесты проверяют маршруты приложения через `TestClient`.

Внешний SpeechKit в таких тестах подменяется мок-объектом, чтобы тесты были стабильными и не зависели от интернета.

Пример запуска:

```bash
./.venv/bin/python -m pytest tests/test_integration.py -q
```

### Тесты Базы Данных

Тесты базы данных используют временный файл SQLite. Это позволяет проверять функции без изменения реальной истории пользователя.

Пример запуска:

```bash
./.venv/bin/python -m pytest tests/test_database.py -q
```

## Общая Команда Проверки

Перед демонстрацией рекомендуется запускать:

```bash
./.venv/bin/python -m pytest tests/test_synthesis_quality.py tests/test_unit.py tests/test_integration.py tests/test_database.py -q
```

Ожидаемый результат — все тесты проходят успешно.

## Проверка SpeechKit

Для проверки доступности SpeechKit используется скрипт:

```bash
./.venv/bin/python scripts/test_speechkit_v3.py --probe
```

Если ответ:

```text
GET -> 405 Method Not Allowed
```

это нормально. Такой результат означает, что сеть до сервиса работает, а endpoint просто ожидает POST-запрос.

Для тестового синтеза:

```bash
./.venv/bin/python scripts/test_speechkit_v3.py --text "Привет, это тест." --voice lera --format MP3 -o demo.mp3
```

## Требования К Окружению

Необходимо:

- Python 3.10 или новее;
- виртуальное окружение `.venv`;
- зависимости из `requirements.txt`;
- установленный `ffmpeg`;
- доступ к интернету;
- `YANDEX_API_KEY`;
- `YANDEX_FOLDER_ID`.

## Установка

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Настройка `.env`

Создать файл `.env` на основе примера:

```bash
cp .env.example .env
```

Заполнить:

```env
YANDEX_API_KEY=your_key_here
YANDEX_FOLDER_ID=your_folder_id_here
```

Файл `.env` не должен попадать в Git.

## Запуск Приложения

```bash
./.venv/bin/uvicorn app.main:app --reload
```

Открыть в браузере:

```text
http://127.0.0.1:8000
```

Также можно использовать скрипт перезапуска:

```bash
bash scripts/restart_server.sh
```

## Диагностика Перед Защитой

Рекомендуемый порядок:

1. Проверить `.env`.
2. Запустить `bash scripts/check_system.sh`.
3. Запустить тесты.
4. Проверить SpeechKit probe.
5. Запустить сервер.
6. Открыть `/health`.
7. Выполнить один короткий синтез.
8. Проверить страницу истории.

## Частые Ошибки

| Ошибка | Причина | Решение |
|--------|---------|---------|
| `ConnectTimeout` | Нет доступа к SpeechKit | Проверить интернет, VPN, фаервол |
| `401` | Неверный ключ | Проверить `YANDEX_API_KEY` |
| `403` | Нет роли у сервисного аккаунта | Выдать роль `ai.speechkit.tts.user` |
| `405` при GET | Нормально для probe | Endpoint принимает POST |
| `address already in use` | Сервер уже запущен | Перезапустить через `scripts/restart_server.sh` |
| Не склеивается MP3 | Нет `ffmpeg` | Установить `ffmpeg` |

## Что Сказать В Работе

> Тестирование проводилось на уровне отдельных функций, маршрутов приложения и работы с базой данных. Для проверки внешнего API используется отдельный диагностический скрипт, так как реальные сетевые вызовы зависят от ключей, интернета и состояния облачного сервиса.

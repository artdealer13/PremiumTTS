# Архитектура

## Общая схема

```mermaid
flowchart LR
    user["Пользователь"] --> ui["HTML + HTMX"]
    ui --> api["FastAPI"]
    api --> client["Клиент SpeechKit"]
    client --> speechkit["Yandex SpeechKit API"]
    speechkit --> client
    client --> audio["MP3-файл"]
    api --> db["SQLite"]
    audio --> ui
```

## Структура проекта

```
app/
  main.py          — маршруты, синтез, кэширование (530 строк)
  yandex_client.py — интеграция с SpeechKit v3 (200 строк)
  database.py      — SQLite: история, папки, избранное (231 строка)
  config.py        — конфигурация из .env (29 строк)
templates/
  index.html       — главная страница
  result.html      — фрагмент результата (HTMX)
  history.html     — история аудио
tests/             — 43 теста
```

## Поток синтеза

1. Пользователь отправляет форму `/synthesize`
2. Проверяются голос и роль
3. Формируется кэш-ключ (MD5 от текста + голос + роль)
4. Если MP3 есть в кэше → возвращается без API
5. Текст разбивается на фрагменты (до 180 символов)
6. Каждый фрагмент → SpeechKit v3 → MP3-байты
7. Фрагменты склеиваются через ffmpeg
8. Файл сохраняется, запись в историю
9. Пользователь получает аудиоплеер

## База данных

```mermaid
erDiagram
    HISTORY {
        integer id PK
        text ts
        text text_preview
        text voice
        text role
        text file_path
        integer is_favorite
        integer folder_id FK
    }
    FOLDERS {
        integer id PK
        text name
        text created_at
    }
    FOLDERS ||--o{ HISTORY : "содержит"
```

Две таблицы, SQLite, один файл `history.db`. При старте `init_db()` создаёт или мигрирует схему.

## Обоснование выбора технологий

| Технология | Почему | Альтернативы |
|------------|--------|-------------|
| **FastAPI** | Async для внешнего API, автовалидация | Flask (нет async), Django (избыточен) |
| **HTMX** | Динамика без SPA, минимум JS | React/Vue (избыточно для 3 страниц) |
| **SQLite** | Не требует сервера, один файл | PostgreSQL (сложнее демонстрировать) |
| **Tailwind CSS** | Утилитарные классы, быстрая стилизация | Bootstrap (менее гибкий) |

## Подход к дизайну

Визуальное качество — такой же навык, как код. Принципы:

- **Тёмная тема** с градиентным фоном
- **Glassmorphism** — полупрозрачные карточки с размытием
- **Один акцентный цвет** (cyan) для интерактивных элементов
- **Микроанимации** — плавные переходы, hover-эффекты
- **Минимализм** — каждый элемент выполняет функцию

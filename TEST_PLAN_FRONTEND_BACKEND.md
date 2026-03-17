# План автотестов для PremiumTTS

## 1. Python (pytest) — backend

### 1.1. `app/routes_static.py`

- **Маршрут `/` рендерит шаблон:**
  - GIVEN тестовый `Config` c существующими файлами CSS и шаблона
  - WHEN вызываем `root()` через `TestClient`
  - THEN статус 200, контент содержит:
    - подстроку `href="/static/css/premium-main.css?v=`
    - подстроку `href="/static/css/highlight-player.css?v=`
    - подстроку `href="/static/css/tailwind.min.css?v=`
  - И все три `v=` содержат непустые хэши (регулярка `v=[0-9a-f]{1,8}`).

- **Версионирование не падает при отсутствии файлов:**
  - GIVEN временный каталог без CSS-файлов
  - WHEN вызываем `css_version()` для несуществующего пути
  - THEN функция возвращает `"dev"` и не кидает исключение.

### 1.2. Логика очистки файлов (`_delete_file_batch`)

- **Удаление реальных файлов:**
  - GIVEN временный каталог с 3 файлами (2 аудио, 1 tmp)
  - WHEN вызываем `_delete_file_batch` на списке путей
  - THEN возвращается `(3, суммарный_размер)`, файлы удалены с диска,
    в логах есть ровно одна строка `Cache cleanup: removed 3 file(s)` и нет спама `Deleted ...`.

- **Игнорирование отсутствующих файлов:**
  - GIVEN список путей, часть из которых уже удалена
  - WHEN вызываем `_delete_file_batch`
  - THEN `deleted_count` считает только реально существующие файлы, отсутствующие не вызывают исключений.

## 2. JS (Vitest) — frontend

> Предполагаем использование Vitest + JSDOM (уже есть в `package.json`), тесты кладём в `static/js/__tests__`.

### 2.1. `static/js/app.js`

#### 2.1.1. `renderVoiceGrid`

- **Показывает скелетоны при пустом списке:**
  - GIVEN контейнер `<div id="voiceGrid"></div>` и пустой список
  - WHEN вызываем `renderVoiceGrid(container, [], onSelect, null)`
  - THEN внутри контейнера создаётся 3 элемента `.voice-card.skeleton.animate-pulse`,
    без обработчиков кликов.

- **Создаёт карточки через DOM API (без XSS):**
  - GIVEN список с голосом `{ id: 'xss', name: '<script>alert(1)</script>', emoji: '<img>' }`
  - WHEN `renderVoiceGrid(...)`
  - THEN `textContent` у `.voice-name` и `.voice-avatar` содержит исходный текст без
    исполнения HTML (проверяем `innerHTML` на отсутствие `<script>` / `<img>`).

- **Обработчик выбора голоса:**
  - GIVEN заглушка `onSelect = vi.fn()`
  - WHEN кликаем по `.voice-card`
  - THEN `onSelect` вызывается с корректным `id`.

- **Кнопка preview не триггерит выбор:**
  - GIVEN `onSelect = vi.fn()` и заглушка `playVoicePreview = vi.fn()`
  - WHEN кликаем по `.voice-preview-btn`
  - THEN вызывается `playVoicePreview` с правильными аргументами,
    но `onSelect` не вызывается (из-за `event.stopPropagation()`).

#### 2.1.2. `setLanguage`

- **Меняет активный язык и локаль бейджа:**
  - GIVEN DOM с `.language-option[data-lang="ru-RU"]`, `.language-option[data-lang="en-US"]`
    и `<span id="activeLangBadge">...`
  - WHEN вызываем `setLanguage("en-US")`
  - THEN:
    - `state.currentLanguage === "en-US"`
    - `.language-option[data-lang="en-US"]` получает класс `active` и `aria-pressed="true"`
    - `badge.textContent === "🇺🇸 English"`
    - `localStorage.getItem("pref_language") === "en-US"`.

- **Переключение обратно на русский:**
  - Аналогично для `"ru-RU"` и текста `"🇷🇺 Русский"`.

#### 2.1.3. Персистентность голосов (`selectVoiceRu`, `selectVoiceEn`)

- **Сохранение RU голоса:**
  - WHEN вызываем `selectVoiceRu("jane")`
  - THEN `state.selectedVoiceRu === "jane"` и `localStorage.getItem("pref_voice_ru") === "jane"`.

- **Сохранение EN голоса:**
  - WHEN вызываем `selectVoiceEn("john")`
  - THEN `state.selectedVoiceEn === "john"` и `localStorage.getItem("pref_voice_en") === "john"`.

### 2.2. `static/js/modules/synthesis.js`

#### 2.2.1. `humanReadableError`

- **Маппинг типичных ошибок:**
  - GIVEN различные строки сообщений:
    - `"401 Unauthorized: OAuth token expired"`
    - `"429 Too Many Requests"`
    - `"voice 'lea' not found"`
    - `"Failed to fetch"`
    - `"NetworkError when attempting to fetch resource."`
    - `"500 Internal Server Error"`
  - WHEN вызываем `humanReadableError(message)`
  - THEN возвращаются ожидаемые человеко-понятные строки (по таблице из промпта).

#### 2.2.2. Обёртка ошибок в `handleSubmit`

- **AbortError не заворачивается:**
  - GIVEN `error = { name: "AbortError", message: "aborted" }`
  - WHEN в тесте вызываем catch-ветку (через мок `api.synthesizePremium` и `reject`)
  - THEN `notify.show` вызывается с `"Синтез отменён"` и типом `"warning"`.

- **Остальные ошибки проходят через humanReadableError:**
  - GIVEN `error = { name: "Error", message: "voice 'lea' not found" }` и заглушку `notify.show = vi.fn()`
  - WHEN выполняется `handleSubmit` и промис отклоняется этой ошибкой
  - THEN `notify.show` вызывается с `"❌ Выбранный голос не поддерживается. Попробуйте другой."` и типом `"error"`.

---


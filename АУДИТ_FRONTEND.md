# Структурный аудит frontend-слоя — PremiumTTS
**Дата:** 2026-03-19
**Файлы:** `static/js/app.js`, `static/js/highlight-player.js`, `static/js/modules/*.js`, `templates/premium_index.html`
**Режим:** только анализ, без изменений кода

---

## ТАБЛИЦА 1 — Зависимости между модулями

| Модуль | Импортирует | Экспортирует | Использует `window.*` / глобалы |
|--------|-------------|--------------|----------------------------------|
| `app.js` | `api` (modules/api.js)<br>`NotificationCenter` (notifications.js)<br>`VoicePresets` (presets.js)<br>`ReaderModule` (reader.js)<br>`HistoryModule` (history.js)<br>`SynthesisModule` (synthesis.js) | ничего (присваивает `window.app`) | `window.app`, `window.__frontendHealth`, `window.__frontendBroken`, `window.location` |
| `modules/api.js` | ничего | `ApiError`, `ApiClient`, `createApiClient`, default `api` | `window.location.origin` (в `buildUrl()`) |
| `modules/notifications.js` | ничего | `NotificationCenter` | нет |
| `modules/synthesis.js` | ничего | `SynthesisModule` | нет |
| `modules/history.js` | ничего | `HistoryModule` | `window.confirm` (2 раза) |
| `modules/reader.js` | ничего | `ReaderModule` | **`HighlightPlayer`** — не импортирован, используется как глобальный класс из `highlight-player.js` (классический `<script>`) |
| `modules/presets.js` | ничего | `VoicePresets` | нет |
| `modules/ssml.js` | ничего | `isValidSsmlText` | нет |
| `modules/text-splitter.js` | ничего | `splitTextIntoChunks`, `CHUNK_SIZE` | нет |
| `highlight-player.js` | ничего (не ES-модуль) | `HighlightPlayer` как **глобальный класс**; CommonJS `module.exports` как запасной вариант | нет |
| `premium_index.html` inline `<script>` | ничего | Глобальные функции: `toggleTheme`, `toggleAdvancedSettings`, `getErrorMessage`, `showShortcutsModal`, `hideShortcutsModal` | `window.app.trackEvent` — **метод не существует** в `PremiumApp` |

### Критичное замечание по зависимостям

`modules/reader.js` использует `HighlightPlayer` на строке 81 как глобальный класс:
```javascript
this.resources.readerPlayer = new HighlightPlayer(...)
```
При этом `highlight-player.js` загружается как классический `<script>` (до `app.js`), а `app.js` — как `type="module"`. ES-модули выполняются **после** классических скриптов, поэтому порядок соблюдён. Но если `highlight-player.js` когда-либо будет переведён в ES-модуль — `reader.js` упадёт с `ReferenceError`.

---

## ТАБЛИЦА 2 — Размер и сложность

| Файл | Строк | Методов / функций | Самый длинный метод (строк) |
|------|-------|-------------------|------------------------------|
| `app.js` | 485 | 25 | `bindEvents()` — 79 строк (280–358) |
| `highlight-player.js` | 352 | 20 | `_renderWords()` — 44 строки (126–170) |
| `modules/synthesis.js` | 196 | 11 | `handleSubmit()` — 65 строк (40–105) |
| `modules/api.js` | 225 | 12 | `request()` — 28 строк (92–119) |
| `modules/history.js` | 169 | 8 | `loadMyHistory()` — 36 строк (86–122) |
| `modules/reader.js` | 156 | 8 (+1 static) | `textToSmartSpans()` — 44 строки (109–153) |
| `modules/notifications.js` | 50 | 1 | `show()` — 38 строк (10–47) |
| `modules/presets.js` | 44 | 2 | `apply()` — 20 строк (15–34) |
| `modules/text-splitter.js` | 51 | 1 | `splitTextIntoChunks()` — 38 строк (14–51) |
| `modules/ssml.js` | 21 | 1 | `isValidSsmlText()` — 11 строк (10–21) |
| **ИТОГО** | **1749** | **~89** | — |

---

## ТАБЛИЦА 3 — Проблемные паттерны

| Файл | Строка | Паттерн | Почему проблема |
|------|--------|---------|-----------------|
| `notifications.js` | 13 | `this.statusEl.innerHTML = message` | `message` может содержать `error.message` из ответа сервера — XSS. Сервер возвращает строку ошибки, она попадает в DOM без экранирования |
| `notifications.js` | 28–31 | `toast.innerHTML = \`...\${message}\`` | Та же проблема. `message` = строка из `synthesis.js:98` → `error.message` → возможно от Yandex API |
| `notifications.js` | 39, 41 | Два `setTimeout` без `clearTimeout` | При быстром вызове `show()` несколько раз подряд (например rage-click) — накапливаются таймеры, тост может быть удалён раньше, чем пользователь прочитал |
| `reader.js` | 85 | `setTimeout(() => player.play(), 120)` без сохранения handle | Если `destroy()` вызван в течение 120 мс, таймер уже нельзя отменить → `play()` вызовется на уничтоженном объекте |
| `reader.js` | 81 | `new HighlightPlayer(...)` без проверки `typeof HighlightPlayer` | Неявная зависимость на глобальный класс. Если `highlight-player.js` не загрузился (например, сетевая ошибка) — `ReferenceError`, весь reader mode падает |
| `history.js` | 130–136 | `userStats.innerHTML = \`...\${stats.total_syntheses}...\`` | Данные из API вставляются в HTML без экранирования. Если сервер вернёт строку со спецсимволами — HTML сломается |
| `history.js` | 61–79 | `innerHTML = files.map(...).join("")` с `escapeHtml()` для имён | Экранирование есть, но `data-play-name="${fileName}"` в строке 70 — атрибут формируется внутри шаблонной строки через `escapeHtml`, что корректно. Паттерн рискован при рефакторинге — легко убрать escape случайно |
| `app.js` | 18 | `let voices = {...}` на уровне модуля | Мутируемый глобальный объект внутри ES-модуля. `loadVoices()` заменяет его целиком. При параллельных вызовах `loadVoices()` (теоретически) возможна гонка |
| `app.js` | 282 | `window.addEventListener("load", ...)` в `bindEvents()` | Слушатель никогда не снимается. При повторном создании `PremiumApp` (например в тестах) — утечка |
| `app.js` | 312, 338 | Два `document.addEventListener("click", ...)` в `bindEvents()` | Оба никогда не снимаются. Растущий массив `clickLog` (строка 338) в памяти |
| `app.js` | 102 | Конструктор `SynthesisModule` — строка ~102 занимает 310+ символов | Нечитаемо. Все options в одну строку — при отладке невозможно понять что передаётся |
| `premium_index.html` | 468, 507 | `window.app.trackEvent(...)` | Метод `trackEvent` отсутствует в `PremiumApp`. Вызов падает в `undefined`. Защита через `window.app &&` есть, но ошибка в логике |
| `premium_index.html` | 20, 188, 356, 435, 438 | `onclick="..."` атрибуты в HTML | Смешивает логику с разметкой. `onclick="app.cleanupFiles(7)"` — прямой вызов через `window.app`, что означает жёсткую зависимость от глобального имени |

---

## ТАБЛИЦА 4 — Покрытие состояний в UI

| Действие | loading-state | error-state | empty-state |
|----------|:---:|:---:|:---:|
| **Синтез** (`handleSubmit`) | ✅ `synthesisBtn.disabled = true`, класс `.processing` | ✅ `notify.show(... "error")` с человекочитаемым текстом | ✅ `validateInput()` блокирует пустой текст |
| **Загрузка голосов** (`loadVoices`) | ⚠️ Скелетон рендерится только если `list.length === 0` в момент вызова `renderVoiceGrid` — но между запросом и ответом сетки нет явного состояния «загружаю...» | ⚠️ Ошибка обрабатывается (`catch`), но пользователю НЕ показывается уведомление — тихий fallback на `fallbackVoices` | ⚠️ Если API вернул пустой список — скелетон остаётся, нет надписи «Нет доступных голосов» |
| **Удаление всех файлов** (`deleteAllFiles`) | ❌ Нет: кнопка не блокируется, нет спиннера — повторный клик отправит второй запрос | ✅ `notify.show(error.message, "error")` | N/A |
| **Удаление старых файлов** (`cleanupFiles`) | ❌ Нет — та же проблема | ✅ `notify.show(error.message, "error")` | N/A |
| **Загрузка истории файлов** (`loadFiles`) | ❌ Нет | ✅ innerHTML = «Не удалось загрузить» | ✅ «No files generated yet» |
| **Загрузка истории запросов** (`loadMyHistory`) | ❌ Нет | ✅ innerHTML = «Не удалось загрузить» | ✅ «История по этой сессии пуста» |
| **Загрузка статистики** (`loadStats`) | ❌ Нет | ✅ innerHTML = «Не удалось загрузить» | ❌ Если `stats = {}` — рендерятся нули без сообщения «нет данных» |
| **Reader mode синтез** (`runReaderMode`) | ✅ через общий `isProcessing` / `startProcessing()` | ✅ через общий catch в `handleSubmit` | ⚠️ Если `segments = []` — `HighlightPlayer` рендерит «Нет данных для подсветки», но в `runReaderMode` нет проверки до вызова `player.load()` |
| **Превью голоса** (`playVoicePreview`) | ❌ Нет: кнопка не блокируется, несколько кликов создают несколько `Audio` объектов | ✅ `notify.show(error.message, "warning")` | N/A |

---

## Сводка

### Критично (влияет на безопасность / надёжность)

1. **XSS в NotificationCenter** — `error.message` с сервера попадает в `innerHTML` без экранирования (`notifications.js:13, 28`)
2. **Неявная глобальная зависимость** — `reader.js` использует `HighlightPlayer` без импорта и без `typeof` проверки

### Высокий приоритет (UX-дефекты)

3. **Нет loading-state** у 5 из 8 async-действий — кнопки не блокируются, возможны дублирующие запросы
4. **`setTimeout` без handle** в `reader.js:85` — невозможно отменить при быстром закрытии
5. **`window.app.trackEvent`** вызывается в HTML, но метода нет — тихий сбой аналитики

### Средний приоритет (технический долг)

6. Накопление незакрытых `addEventListener` на `window` и `document`
7. Мутируемый `let voices` на уровне модуля
8. `onclick=` атрибуты в HTML при уже существующей системе событий в `bindEvents()`
9. Конструктор `SynthesisModule` — одна строка 310+ символов

### Хорошо сделано (для курсовой)

- `HistoryModule` использует `escapeHtml()` для всех данных из API
- `HighlightPlayer._teardownAudio()` корректно снимает все audio-слушатели через `_boundHandlers`
- `SynthesisModule.handleSubmit()` обрабатывает `AbortError` отдельно от сетевых ошибок
- `ApiClient` единообразно оборачивает все HTTP-запросы — нет сырых `fetch()` вне api.js
- Разделение на ES-модули выполнено логично: каждый модуль — одна ответственность

# Magnolia TTS — архитектура фронтенда (`static/js/`)

Снимок: **18 JS-файлов** в `static/js/` (включая `modules/`). Счётчик строк — по `splitlines()` (последняя строка файла).

---

## Карточки модулей

| Поле | Значение |
|------|----------|
| **Файл** | `app.js` |
| **Строк** | 1698 |
| **Роль** | Точка входа ES-модуля: класс `PremiumApp`, связывает API, синтез, историю, reader, пресеты, health, Sprint P1–P4. |
| **Экспорты** | Нет именованных экспортов; побочный эффект: `window.app = new PremiumApp()`. |
| **Зависимости** | `./modules/api.js`, `notifications.js`, `presets.js`, `reader.js`, `history.js`, `synthesis.js`, `shortcuts.js`, `dragDrop.js`, `quickActions.js`, `settingsPersistence.js`, `onboarding.js`, `batchMode.js`, `synthesisErrorRecovery.js`, `shareUi.js`. |
| **DOM** | Центральный объект `this.elements`: `#ttsForm`, `#text`, `#synthesisBtn`, `#statusMessage`, `#mixedLanguageCheckbox`, `#readerModeToggle`, `.language-option`, `#toastContainer`, `#singleVoiceSection` / `#dualVoiceSection`, `#voiceGrid*` , `#qualityPreset`, `#format`, `#sampleRate`, `#speed`, `#emotion`, `#style`, `#useSsml`, блок прогресса (`#progressSection`, `#progressFill`, …), reader (`#readerPanel`, …), `#unifiedHistoryList`, `#userStats`, аудио-секция (`#audioSection`, `#audioPlayer`, …). Дополнительно: `#confirmModal*`, `#cleanupFilesBtn`, `#batchModeCheckbox`, `#uploadBtn`, `#textFile`, `#charCount`, `#offlineBar`, health UI, quick repeat / share и др. (см. `grep getElementById` в файле). |
| **Глобальное состояние** | `window.app`; `window.__frontendHealth`, `window.__frontendBroken`; чтение `window.__lastApiError` в `onDone` синтеза; модульные `voices`, `SESSION_ID` (`localStorage session_id`); `localStorage` / `sessionStorage` (язык, голоса, синтез «завис»). |
| **API-вызовы** | Через дефолтный `api`: `/voices`, `/synthesize_premium`, `/synthesize_v2`, `/files`, `/api/history`, `/api/stats`, `/files/cleanup`, `/files/all`, `/health`, `/api/voice-preview/…`, `/api/frontend/log`, `/api/frontend/status`. |
| **Чистые (относительно)** | `detectMixedLanguageContent`, `ensureSessionId` (I/O через storage), `validateBeforeSynthesis` (логика без DOM, но читает `elements`/`state`). |
| **Грязные** | Конструктор, `bindEvents`, `setupUploadHandlers`, `loadVoices`, `renderVoiceGrid`, health UI, `playAudio`, `runBatchSynthesis`, обработчики и т.д. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `highlight-player.js` |
| **Строк** | 353 |
| **Роль** | Виджет плеера с подсветкой слов/сегментов по таймкодам (подключается **до** `app.js` как обычный `<script>`, не ES-модуль). |
| **Экспорты** | Класс `HighlightPlayer` в глобальной области (браузер); `module.exports = HighlightPlayer` для Node/тестов. |
| **Зависимости** | Нет `import`/`require` в рантайме браузера. |
| **DOM** | Внутри переданного `container`: `.highlight-player`, `.btn-play`, `.progress-bar`, `.progress-fill`, `.progress-handle`, `.time-display`, `.text-display`, `.word`, `.segment`, `#hp-w-*`. |
| **Глобальное состояние** | Нет (локально в инстансе). |
| **API-вызовы** | Нет. |
| **Чистые** | `_escHtml`, `_fmtTime`. |
| **Грязные** | `load`, `_render*`, `_onTimeUpdate`, `_highlightWord`, обработчики кликов/аудио. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/api.js` |
| **Строк** | 281 |
| **Роль** | HTTP-клиент: `fetch`, разбор ответов, обёртки маршрутов Magnolia. |
| **Экспорты** | `ApiError`, `ApiClient`, `createApiClient`, **default** — singleton `api`. |
| **Зависимости** | Нет импортов других проектных модулей. |
| **DOM** | Нет прямых селекторов. |
| **Глобальное состояние** | Читает/пишет `window.app` (лог, health); при ошибке HTTP — `window.__lastApiError`. |
| **API-вызовы** | См. методы `ApiClient`: `/synthesize_premium`, `/synthesize_v2`, `/files`, `/api/history`, `/api/stats`, `/files/cleanup`, `/files/all`, `/health`, `/voices`, `/api/voice-preview/:id`, `/api/frontend/log`, `/api/frontend/status`. |
| **Чистые** | `buildUrl`, `parseResponseBody` (чистые при заданном `response`), `buildApiError` (async, зависит от `response`). |
| **Грязные** | `ApiClient.request`, `log`, все методы с `fetch`. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/synthesis.js` |
| **Строк** | 366 |
| **Роль** | Отправка формы синтеза, прогресс, reader-режим, сборка `FormData`. |
| **Экспорты** | `SynthesisModule` (default). |
| **Зависимости** | Нет импортов; получает `api` и колбэки из `app.js`. |
| **DOM** | `this.elements.*`; `document.getElementById("progressFill"|"progressText"|"estimatedTime")`; `document.querySelector('input[name="outputType"]:checked')`. |
| **Глобальное состояние** | Через `this.state`, `this.resources` (переданы снаружи). |
| **API-вызовы** | `api.synthesizePremium`, `api.synthesizeReader`. |
| **Чистые** | `parseFilenameFromDisposition`, `formatSize`, `humanReadableError` (строка→строка), `_defaultValidateGate` (логика валидации без DOM, но читает elements/state), `buildFormData` (читает DOM). |
| **Грязные** | `handleSubmit`, `runReaderMode`, `showProgress`/`updateProgress`/`hideProgress`, побочные эффекты аудио/уведомлений. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/history.js` |
| **Строк** | 261 |
| **Роль** | Единый список файлов (диск + сессия), вкладки фильтра, статистика, cleanup/delete. |
| **Экспорты** | `HistoryModule` (default). Внутренние хелперы **не** экспортируются (`buildUnifiedItems`, `escapeHtml`, …). |
| **Зависимости** | Нет; `api` инжектится. |
| **DOM** | `unifiedHistoryList`, `userStats`; делегирование `[data-play-url]`, `[data-unified-filter]`. |
| **Глобальное состояние** | Нет `window`; внутренний `_filter`, `_items`. |
| **API-вызовы** | `getFiles`, `getHistory`, `getStats`, `cleanupFiles`, `deleteAllFiles`. |
| **Чистые** | `formatDate`, `formatSize`, `parseSortDate`, `buildUnifiedItems` (чистые функции уровня данных). |
| **Грязные** | `bind`, `loadUnified`, `renderUnifiedList`, `loadStats`, `cleanupFiles`, `deleteAllFiles`. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/reader.js` |
| **Строк** | 156 |
| **Роль** | Режим чтения: превью HTML, интеграция с **глобальным** `HighlightPlayer`. |
| **Экспорты** | `ReaderModule` (default); статический `textToSmartSpans`. |
| **Зависимости** | Нет импорта — ожидается глобальный `HighlightPlayer` из `highlight-player.js`. |
| **DOM** | `readerModeToggle`, `readerPanel`, `readerPreview`, `readerPlayerContainer`, `readerStats`, `text`. |
| **Глобальное состояние** | `this.state`, `this.resources.readerPlayer`. |
| **API-вызовы** | Нет (синтез вызывает `app`/`synthesis`). |
| **Чистые** | `ReaderModule.textToSmartSpans` (генерация HTML + счётчики; `escapeHtml` — локальная). |
| **Грязные** | `toggle`, `updatePreview`, `setupFromSynthesis`. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/notifications.js` |
| **Строк** | 72 |
| **Роль** | Статус-строка + стек toast’ов. |
| **Экспорты** | `NotificationCenter` (default). |
| **Зависимости** | Нет. |
| **DOM** | Переданные `statusEl`, `toastContainer`; динамическое создание `.toast`. |
| **Глобальное состояние** | Нет. |
| **API-вызовы** | Нет. |
| **Чистые** | Нет выделенных чистых публичных функций. |
| **Грязные** | `show` (DOM + `setTimeout`). |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/presets.js` |
| **Строк** | 44 |
| **Роль** | Пресеты качества (скорость, эмоция, стиль, SSML). |
| **Экспорты** | `VoicePresets` (default). |
| **Зависимости** | Нет. |
| **DOM** | `speed`, `emotion`, `style`, `useSsml`, `qualityPreset`. |
| **Глобальное состояние** | `this.state`. |
| **API-вызовы** | Нет. |
| **Чистые** | `DEFAULT_PRESETS` — константа. |
| **Грязные** | `apply`, `markCustom`. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/shortcuts.js` |
| **Строк** | 76 |
| **Роль** | Горячие клавиши (Ctrl/Cmd+Enter, Escape, share, paste). |
| **Экспорты** | `formatShortcut`, `installKeyboardShortcuts`. |
| **Зависимости** | Нет. |
| **DOM** | `#text`, `#ttsForm`, `#confirmModal`, `#audioDownloadBtn`, `#audioPlayer`. |
| **Глобальное состояние** | Замыкание по `app` (переданный инстанс). |
| **API-вызовы** | Нет. |
| **Чистые** | `formatShortcut` (почти; зависит от `navigator.platform`). |
| **Грязные** | `installKeyboardShortcuts` (слушатели `document`). |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/dragDrop.js` |
| **Строк** | 119 |
| **Роль** | Глобальный drag&drop и paste текстовых файлов в поле ввода. |
| **Экспорты** | `installGlobalDragDrop`. |
| **Зависимости** | Нет. |
| **DOM** | Оверлей `.sprint4-drag-overlay`; `#text`. |
| **Глобальное состояние** | Замыкание по `app`. |
| **API-вызовы** | Нет. |
| **Чистые** | Нет. |
| **Грязные** | `installGlobalDragDrop`. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/quickActions.js` |
| **Строк** | 90 |
| **Роль** | localStorage: избранные голоса, последний синтез, недавние тексты. |
| **Экспорты** | `loadFavoriteVoiceIds`, `saveFavoriteVoiceIds`, `toggleFavoriteVoice`, `saveLastSynthesisSnapshot`, `loadLastSynthesisSnapshot`, `pushRecentText`, `loadRecentTexts`. |
| **Зависимости** | Нет. |
| **DOM** | Нет прямых селекторов (опционально читает `elements` из аргументов). |
| **Глобальное состояние** | `localStorage` ключи `magnolia_*`. |
| **API-вызовы** | Нет. |
| **Чистые** | Логика преобразования массивов без I/O — внутри функций смешана с `localStorage`. |
| **Грязные** | Все экспорты (I/O). |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/settingsPersistence.js` |
| **Строк** | 38 |
| **Роль** | Версионированные настройки в `localStorage` (`magnolia_settings_*`). |
| **Экспорты** | `settingsKey`, `saveSetting`, `loadSetting`, `resetAllSettings`. |
| **Зависимости** | Нет. |
| **DOM** | Нет. |
| **Глобальное состояние** | `localStorage`. |
| **API-вызовы** | Нет. |
| **Чистые** | `settingsKey` (строка→строка). |
| **Грязные** | `saveSetting`, `loadSetting`, `resetAllSettings`. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/onboarding.js` |
| **Строк** | 108 |
| **Роль** | Онбординг первого визита (оверлей, шаги). |
| **Экспорты** | `isOnboardingDone`, `setOnboardingDone`, `resetOnboarding`, `startOnboardingFlow`. |
| **Зависимости** | Нет. |
| **DOM** | `#text`, `#synthesisBtn`, `.voice-pill`, `#voiceGrid`, кнопки `#onbNext`, `#onbSkip`, `#onbExample`. |
| **Глобальное состояние** | `localStorage` ключ `magnolia_onboarding_completed`. |
| **API-вызовы** | Нет. |
| **Чистые** | `isOnboardingDone` (чтение storage — побочный эффект). |
| **Грязные** | `startOnboardingFlow` и флаги завершения. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/batchMode.js` |
| **Строк** | 15 |
| **Роль** | Разделение текста пакетного режима по `---`. |
| **Экспорты** | `splitBatchText`, `countBatchFragments`. |
| **Зависимости** | Нет. |
| **DOM** | Нет. |
| **Глобальное состояние** | Нет. |
| **API-вызовы** | Нет. |
| **Чистые** | `splitBatchText`, `countBatchFragments`. |
| **Грязные** | Нет. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/synthesisErrorRecovery.js` |
| **Строк** | 50 |
| **Роль** | Фабрика колбэка восстановления после ошибки синтеза (toast + retry). |
| **Экспорты** | `createSynthesisErrorHandler`. |
| **Зависимости** | Нет. |
| **DOM** | `#ttsForm` (`requestSubmit`). |
| **Глобальное состояние** | Замыкание по `app`. |
| **API-вызовы** | Нет. |
| **Чистые** | Нет. |
| **Грязные** | Возвращаемая функция-обработчик. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/shareUi.js` |
| **Строк** | 25 |
| **Роль** | Web Share API для файла и копирование в буфер. |
| **Экспорты** | `tryWebShareFile`, `copyTextToClipboard`. |
| **Зависимости** | Нет. |
| **DOM** | Нет. |
| **Глобальное состояние** | `navigator.share`, `navigator.clipboard`. |
| **API-вызовы** | Нет (только браузерные API). |
| **Чистые** | Нет (всё async I/O). |
| **Грязные** | Оба экспорта. |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/ssml.js` |
| **Строк** | 21 |
| **Роль** | Проверка SSML-обёртки и парсинг XML через `DOMParser`. |
| **Экспорты** | `isValidSsmlText`. |
| **Зависимости** | Нет. |
| **DOM** | `DOMParser` / виртуальный документ (не страница). |
| **Глобальное состояние** | Нет. |
| **API-вызовы** | Нет. |
| **Чистые** | `isValidSsmlText` (идеально тестируется изолированно). |
| **Грязные** | Нет (кроме использования `DOMParser` как движка). |

---

| Поле | Значение |
|------|----------|
| **Файл** | `modules/text-splitter.js` |
| **Строк** | 51 |
| **Роль** | Дробление текста на чанки по предложениям (лимит 4000). |
| **Экспорты** | `CHUNK_SIZE`, `splitTextIntoChunks`. |
| **Зависимости** | Нет. |
| **DOM** | Нет. |
| **Глобальное состояние** | Нет. |
| **API-вызовы** | Нет. |
| **Чистые** | `splitTextIntoChunks` (+ константа). |
| **Грязные** | Нет. |

**Примечание:** `ssml.js` и `text-splitter.js` **не импортируются** из `app.js`; используются в **Vitest** и как выделенные утилиты. Продакшен-бандл идёт через `app.js` + глобальный `highlight-player.js`.

---

## 1. Граф зависимостей (ASCII)

Подключение в шаблоне: сначала **`highlight-player.js`**, затем **`app.js`** (type=module).

```
                    ┌─────────────────────┐
                    │ highlight-player.js │  (глобальный класс, без import)
                    └──────────┬──────────┘
                               │ HighlightPlayer
                               ▼
┌──────────┐    imports     ┌─────────────┐     ┌────────────┐
│  app.js  │ ──────────────►│ reader.js   │     │ history.js │──┐
│ (entry)  │                └─────────────┘     └────────────┘  │
└────┬─────┘                       │                    │         │
     │                             │                    │         │
     ├─────────────────────────────┼────────────────────┘         │
     │                             │                              │
     ├────────► synthesis.js ◄─────┘ (reader опционально)         │
     │              │                                              │
     │              └──────────────────────► api.js ◄──────────────┘
     ├────────► notifications.js
     ├────────► presets.js
     ├────────► shortcuts.js
     ├────────► dragDrop.js
     ├────────► quickActions.js        (только localStorage)
     ├────────► settingsPersistence.js
     ├────────► onboarding.js
     ├────────► batchMode.js ──────────────► (используется в app.runBatchSynthesis)
     ├────────► synthesisErrorRecovery.js ─► (замыкание на app, дергает DOM)
     └────────► shareUi.js

Орфаны (нет import из app.js):
  text-splitter.js ── тесты / утилита
  ssml.js          ── тесты / утилита
```

Упрощённо «звезда» от **`app.js`**:

```
                    api.js
                      ▲
         ┌────────────┼────────────┐
         │            │            │
   history.js   synthesis.js   (все остальные модули кроме highlight-player)
         │            │
         └────────────┴── api (singleton)

highlight-player.js ──► reader.js (через глобальный класс)
```

---

## 2. Проблемные зоны

### Функции / блоки > 50 строк (кандидаты на разбиение)

| Место | Примерный размер | Комментарий |
|-------|------------------|-------------|
| `PremiumApp.constructor` | ~220 строк | Инициализация модулей, колбэки синтеза, таймеры, health. |
| `PremiumApp.bindEvents` | ~180 строк | Много обработчиков в одном методе. |
| `PremiumApp.setupUploadHandlers` | ~100 строк | Загрузка файла, валидация, FileReader. |
| `SynthesisModule.handleSubmit` | ~130+ строк | Валидация, optimistic progress, reader vs premium, catch/finally. |
| `HistoryModule.renderUnifiedList` | ~60 строк | Шаблонная строка HTML. |
| `HighlightPlayer._renderWords` / `_renderWordsFromAlignment` | до ~40–45 | Близко к порогу; при росте — вынести рендер. |

### Глобальные переменные, расшаренные между модулями

| Имя | Где задаётся | Кто читает |
|-----|----------------|------------|
| `window.app` | `app.js` | `api.js` (`log`, health), тесты/e2e, колбэки. |
| `window.__lastApiError` | `api.js` при HTTP-ошибке | `app.js` в `onDone` синтеза. |
| `window.__frontendHealth` | `app.js` | Диагностика. |
| `window.__frontendBroken` | `app.js` | Флаг «сломанный» фронт. |
| Глобальный `HighlightPlayer` | `highlight-player.js` | `reader.js` без import. |
| Модульный `voices` в `app.js` | Загрузка `/voices` | Рендер сеток голосов. |

### Функции без экспорта (сложнее тестировать извне)

- `app.js`: вся логика в методах класса без реэкспорта; тесты опираются на `window.app` или нужно выносить чистые функции.
- `history.js`: `escapeHtml`, `formatDate`, `buildUnifiedItems`, `escapeHtml` в шаблонах — **не экспортируются**.
- `synthesis.js`: `parseFilenameFromDisposition`, `formatSize` — **не экспортируются**.
- `reader.js`: локальный `escapeHtml` — **не экспортируется** (дублирует history).
- `highlight-player.js`: `_escHtml`, `_fmtTime` — приватные.

### Дублирующийся код

- **`escapeHtml`**: отдельные копии в `reader.js` и `history.js`.
- **`formatSize`**: в `synthesis.js` и `history.js`.
- **Валидация перед синтезом**: `PremiumApp.validateBeforeSynthesis` и `SynthesisModule._defaultValidateGate` — намеренный дубль для тестов/изоляции; риск рассинхрона при изменении правил.
- **Проверка «online»**: и в gate, и отдельными ветками в `runBatchSynthesis` / других местах.

---

*Документ сгенерирован для навигации по тестам и рефакторингу; при изменении файлов обновите строки и список селекторов.*

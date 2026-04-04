# Magnolia TTS — Frontend Audit (T1.1 + T1.2)

## Scope Lock

- Goal: собрать карту модулей фронтенда и матрицу тестового покрытия перед дальнейшими изменениями.
- Editable files: `docs/FRONTEND_AUDIT_T1.1_T1.2.md`.
- Done criteria: есть карточки по всем JS-файлам, dependency graph, проблемные зоны, матрица покрытия и топ-10 функций.

## T1.1 — Карта JS-модулей

| Файл | Строк | Роль | Экспорты | Зависимости | DOM-элементы (ключевые) | Глобальное состояние | API-вызовы | Чистые функции | Грязные функции |
|---|---:|---|---|---|---|---|---|---|---|
| `app.js` | 1804 | Оркестратор фронтенда | `window.app = new PremiumApp()` | почти все `modules/*` | `#text`, `#synthesisBtn`, `#voiceSelectRu`, `#voiceSelectEn`, `#historyCount`, `#quickSettingsPopover`, etc | `localStorage`, `sessionStorage`, `window.__frontend*` | через `api` | `detectMixedLanguageContent` | почти все методы класса |
| `highlight-player.js` | 353 | Подсветка слов и аудио-тайминг | class (implicit by file usage) | none | `.btn-play`, `.progress-bar`, `.word` | internal instance state | нет | parsing helpers | player lifecycle |
| `modules/api.js` | 282 | HTTP client + error normalization | `ApiError`, `ApiClient`, `createApiClient`, default | `fetch`, `window.app` | нет | `window.__lastApiError` | `/voices`, `/health`, `/synthesize_*`, `/files`, `/api/*` | `buildUrl` | `request`, `postForm`, etc |
| `modules/synthesis.js` | 367 | Сабмит синтеза, прогресс, payload | `SynthesisModule`, default | `api` (инжект), `reader` (инжект) | `#progressFill`, `#progressText`, `input[name="outputType"]` | `resources.currentController` | `/synthesize_premium`, `/synthesize_v2` | `parseFilenameFromDisposition`, `formatSize` | `handleSubmit`, `runReaderMode` |
| `modules/history.js` | 359 | Плоский список истории (F3), превью текста из API + `localStorage` (`HISTORY_TEXT_KEY` / `HISTORY_VOICE_KEY`), undo | `HistoryModule`, default | `api` (инжект), `notify` | `#unifiedHistoryList`, `#historyCount` | internal `_items`, `_pendingRemove` | `/files`, `/api/history`, `/api/stats` | `formatDate`, `formatSize`, `truncateText` | `loadUnified`, `removeWithUndo` |
| `modules/reader.js` | 156 | Reader mode preview/статы | `ReaderModule`, default | `HighlightPlayer` (global runtime) | `#readerPanel`, `#readerPreview`, `#readerStats` | `state.readerModeActive` | нет прямых | `textToSmartSpans` | `toggle`, `setupFromSynthesis` |
| `modules/notifications.js` | 72 | Toast/status messaging | `NotificationCenter`, default | none | toast container nodes | none | нет | none | `show` |
| `modules/presets.js` | 45 | Preset application to controls | `VoicePresets`, default | none | controls from injected `elements` | writes `state.activePreset` | нет | `DEFAULT_PRESET` map usage | `apply`, `markCustom` |
| `modules/shortcuts.js` | 76 | Keyboard shortcuts | `formatShortcut`, `installKeyboardShortcuts` | none | `#text`, `#ttsForm`, `#audioPlayer` | none | нет | `formatShortcut` | `installKeyboardShortcuts` |
| `modules/dragDrop.js` | 120 | Drag-drop/paste file upload | `installGlobalDragDrop` | none | `#text` + overlay | none | нет | none | whole module behavior |
| `modules/onboarding.js` | 109 | Guided onboarding (3 шага: текст → `#voiceSelectRu` → `#synthesisBtn`) | `isOnboardingDone`, `setOnboardingDone`, `resetOnboarding`, `startOnboardingFlow` | none | `#text`, `#voiceSelectRu`, `#synthesisBtn` | `localStorage` (`magnolia_onboarding_completed`) | нет | `isOnboardingDone` | `startOnboardingFlow` |
| `modules/quickActions.js` | 90 | Favorite/recent snapshots | multiple functions | none | none | `localStorage` | нет | most functions | none significant |
| `modules/settingsPersistence.js` | 38 | Persist settings to storage | `settingsKey`, `saveSetting`, `loadSetting`, `resetAllSettings` | none | none | `localStorage` | нет | all | none |
| `modules/shareUi.js` | 26 | Web Share / clipboard | `tryWebShareFile`, `copyTextToClipboard` | browser APIs | none | navigator state | нет | none | both functions |
| `modules/synthesisErrorRecovery.js` | 50 | Human-readable retry recovery | `createSynthesisErrorHandler` | none | `#ttsForm` (retry action) | none | нет | message mapping | handler side effects |
| `modules/ssml.js` | 22 | SSML validation | `isValidSsmlText` | `DOMParser` | none | none | нет | `isValidSsmlText` | none |
| `modules/text-splitter.js` | 52 | Split text into chunks | `CHUNK_SIZE`, `splitTextIntoChunks` | none | none | none | нет | `splitTextIntoChunks` | none |
| `modules/batchMode.js` | 14 | Batch separators split/count | `splitBatchText`, `countBatchFragments` | none | none | none | нет | both | none |

### Dependency graph (ASCII)

```text
app.js
 ├─> modules/api.js
 ├─> modules/synthesis.js ──> (uses api injected)
 ├─> modules/history.js ────> (uses api injected)
 ├─> modules/reader.js
 ├─> modules/notifications.js
 ├─> modules/presets.js
 ├─> modules/shortcuts.js
 ├─> modules/dragDrop.js
 ├─> modules/quickActions.js
 ├─> modules/settingsPersistence.js
 ├─> modules/onboarding.js
 ├─> modules/batchMode.js
 ├─> modules/shareUi.js
 └─> modules/synthesisErrorRecovery.js
```

### Проблемные зоны

- `app.js` слишком большой (1800+ строк), содержит одновременно orchestration + UI behaviors + diagnostics.
- Много legacy/compatibility IDs в DOM-слое, которые затрудняют изоляцию тестов.
- Есть функции, которые тестируются только через косвенные сценарии, а не напрямую (например, некоторые private helpers в `app.js`).
- E2E слой пока jsdom-ориентированный; пока нет полноценного browser-run smoke.

### Sprint F1–F8 (UI слой, актуально для карты)

- Нейтральная CTA синтеза, чистый блок синтеза, шестерня настроек в шапке; история без поиска/переключателей/групп, плоский список; подписи к записям из превью текста + API + `localStorage`; Play/Download как текстовые ссылки; справка и счётчик символов согласованы с UI. Детали: `docs/SPRINT4_USER_JOURNEYS.md`, `docs/SALUTESPEECH_R2_4_SIDE_BY_SIDE.md`, чеклисты в `docs/SPRINT*_*.md`.

## T1.2 — Матрица тестового покрытия

Текущий набор тестов (3-слойный): `tests/unit/*`, `tests/integration/*`, `tests/e2e/*`, плюс legacy `tests/js/*`. P0 DOM: `tests/integration/p0-flow.integration.test.js`, `tests/integration/update-char-count.integration.test.js` (`PremiumApp.updateCharCount`).

| Модуль | Функция/метод | Тип | Тест? | Зелёный? | P |
|---|---|---|---|---|---|
| `modules/synthesis.js` | `handleSubmit` | DOM+API | ✓ | ✓ | P0 |
| `app.js` (mirror in tests) | `validateBeforeSynthesis` | чистая логика | ✓ | частично | P0 |
| `modules/api.js` | `request/get/post` | API | ✓ | частично | P0 |
| `modules/api.js` | `getVoices`/`synthesizePremium` | API | ✓ | частично | P0 |
| `modules/text-splitter.js` | `splitTextIntoChunks` | чистая | ✓ | ✓ | P0 |
| `modules/batchMode.js` | `splitBatchText` | чистая | ✓ | ✓ | P1 |
| `modules/ssml.js` | `isValidSsmlText` | чистая | ✓ | ✓ | P1 |
| `app.js` | `loadVoices` | DOM+API | ✓ | частично | P0 |
| `app.js` | `updateCharCount` | DOM | ✓ | ✓ | P0 |
| `modules/history.js` | `removeWithUndo` | DOM+state | ✓ | ✓ | P1 |
| `modules/reader.js` | `textToSmartSpans` | чистая | ✓ | ✓ | P2 |
| `modules/notifications.js` | `show` | DOM | ✓ | ✓ | P1 |
| `modules/dragDrop.js` | `installGlobalDragDrop` | DOM | ✓ | ✓ | P1 |
| `modules/shareUi.js` | `tryWebShareFile` / `copyTextToClipboard` | mock APIs | ✓ | ✓ | P1 |
| `modules/api.js` | `synthesizeReader` / `logFrontend` | API | ✓ | ✓ | P1 |
| `modules/api.js` | `getVoicePreview` | API | ✓ | ✓ | P1 |
| `modules/synthesisErrorRecovery.js` | `createSynthesisErrorHandler` | DOM+notify | ✓ | ✓ | P1 |
| `modules/onboarding.js` | `startOnboardingFlow` | DOM | ✓ | ✓ | P2 |

### Итого покрытия

- Всего публичных функций/методов (практически значимых): ~35
- Покрыто тестами: ~24 (оценка по матрице выше)
- Покрытие по функциям: ~58% (см. матрицу)
- Критичный P0 `app.updateCharCount` закрыт тестом `tests/integration/update-char-count.integration.test.js`.

### ТОП-10 функций для покрытия (закрыто по состоянию на follow-up после зелёного `npm test`)

1. ~~`app.updateCharCount`~~ — `update-char-count.integration.test.js`.
2. ~~`modules/history.removeWithUndo`~~ — `history-undo.integration.test.js`.
3. ~~`modules/dragDrop.installGlobalDragDrop`~~ — `drag-drop.integration.test.js`.
4. ~~`modules/synthesis.handleSubmit`~~ — `synthesis-happy-path.integration.test.js` + `p0-flow`.
5. ~~`modules/reader.textToSmartSpans`~~ — `text-to-smart-spans.unit.test.js`.
6. ~~`modules/notifications.show`~~ — `notifications.integration.test.js`.
7. ~~`modules/shareUi.tryWebShareFile`~~ / clipboard — `share-ui.unit.test.js`.
8. ~~`modules/api.synthesizeReader`~~ — `api-client.unit.test.js`.
9. ~~`modules/api.logFrontend`~~ — `api-client.unit.test.js`.
10. ~~`modules/onboarding.startOnboardingFlow`~~ — `onboarding.integration.test.js`.

**Следующий фокус (вне ТОП-10):** ~~`getVoicePreview`~~ / ~~`synthesisErrorRecovery`~~ — `api-client.unit.test.js`, `synthesis-error-recovery.unit.test.js`; дальше: e2e в реальном браузере (Playwright и т.п.), дробление `app.js`.

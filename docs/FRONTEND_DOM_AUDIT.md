# Sprint 0.0 — DOM ↔ `static/js/app.js` (снимок)

Источник: `PremiumApp` (`app.js`), шаблон `templates/premium_index.html`.  
Статус **живой** = есть обработчик или чтение из элемента в рантайме; **мёртвый** = id в JS, элемента нет в HTML; **без обработчика** = id в HTML, в `app.js` нет привязки.

## Таблица id из JS

| id | Где в коде | Обработчик / использование | Статус |
|----|------------|----------------------------|--------|
| `ttsForm` | `elements`, submit | `addEventListener("submit", …)` | живой |
| `text` | `elements`, upload, char count | `input` → preview + `updateCharCount` | живой |
| `synthesisBtn` | `elements`, click → `requestSubmit` | click (и disabled-hit через capture) | живой |
| `statusMessage` | NotificationCenter | через `notify` | живой |
| `mixToggle` | `elements` | click → `toggleMixedMode` | живой |
| `readerModeToggle` | `elements` | click → reader + лог | живой |
| `processTextBtn` | `elements` | click → reader | живой |
| `language-option` | class, не id | click → `setLanguage` | живой |
| `toastContainer` | `elements` | тосты | живой |
| `singleVoiceSection` / `dualVoiceSection` | `elements` | class toggle mixed mode | живой |
| `voiceGrid` / `voiceGridRu` / `voiceGridEn` | `elements` | рендер карточек | живой |
| `qualityPreset` … `useSsml` | `elements` | change / presets | живой |
| `progressSection`, `progressFill`, `progressText`, `estimatedTime`, `currentChunk`, `totalChunks`, `progressPercent` | `elements`, synthesis | прогресс синтеза | живой |
| `readerPanel` … | `elements` | reader module | живой |
| `filesList`, `myHistoryList`, `userStats` | `elements` | history | живой |
| `audioSection`, `audioPlayer`, `audioFileName`, `audioDownloadBtn` | `elements` | плеер | живой |
| `uploadBtn` | `setupUploadHandlers` | click → file | живой |
| `textFile` | `setupUploadHandlers` | change → FileReader | живой |
| `fileUploadStatus` | `setupUploadHandlers` | текст статуса файла | живой |
| `charCount`, `lengthBar` | `updateCharCount` | обновление счётчика | живой |
| `termLayerToggle` | `setupTermLayerHint` | optional; если id нет — skip | условный |
| `confirmModal`, `confirmCancelBtn`, `confirmOkBtn`, `confirmTitle`, `confirmMessage` | confirm flow | модалка удаления | живой |
| `cancelBtn` | `setupCancelHandler` | abort | живой |
| `statusPanel`, `statusErrorText` | `setStatus` | частично (классы status-*) | живой |
| `enVoiceNotice` | `setLanguage` | toggle видимости | живой |
| `activeLangBadge` | `setLanguage` | optional (если нет в HTML — skip) | условный |

## HTML id без обработчика в `app.js` (только разметка / inline / другой скрипт)

- `maxChars`, `progressPercent` (если есть) — обновляются из JS косвенно или статичны.
- `tabSession` / `tabFiles` — переключение через **inline `onclick`** в шаблоне, не через `app.js`.
- `cleanupFilesBtn`, `deleteAllBtn` — **inline `onclick`** → `window.app?.cleanupFiles` / `deleteAllFiles`.
- `shortcutsModal` — функции в inline `<script>` в шаблоне.
- `systemStatus` — статичный блок в header (нет логики в `app.js` на момент аудита).

## Соответствие «7 мёртвым группам» аудита

После восстановления (upload, char/length, progress mapping, cancel, status, disabled-feedback, confirm-modal) критичные сценарии закрыты; оставшиеся риски — **условные id** (`termLayer*`, `activeLangBadge`) и **inline-обработчики** табов/опасной зоны.

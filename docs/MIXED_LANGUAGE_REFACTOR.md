# Разделение `mixedLanguageMode` → UI + payload (Sprint 1.3)

## Флаги

| Флаг | Назначение |
|------|------------|
| **`mixedLanguageUI`** | Видимость секций: один голос vs RU+EN (тоггл «Смешанный RU/EN»). |
| **`mixedLanguagePayload`** | Валидация и `FormData` для API: нужны ли `voiceRu`/`voiceEn` и `language: mixed`. |

## Связь

- При переключении тоггла: если UI включён → `mixedLanguagePayload = true`; если выключен → payload пересчитывается из текста (`detectMixedLanguageContent`).
- Текст без смешения при выключенном UI → `mixedLanguagePayload = false`.
- Текст с явным смешением (кириллица + латиница в достаточном объёме или SSML с `lang`) при **выключенном** UI → `mixedLanguagePayload = true` (payload может быть mixed без показа двух сеток).

## Таблица замен в `app.js`

| Место | Было | Стало |
|-------|------|--------|
| `state` | `mixedLanguageMode` | `mixedLanguageUI`, `mixedLanguagePayload` |
| `toggleMixedMode` | переключал один флаг | `mixedLanguageUI` + `syncMixedLanguagePayloadFromText()` |
| Hit-test toast / disabled synth | `mixedLanguageMode` | `mixedLanguagePayload` |
| `voice_selected` / `mixed_mode_toggle` логи | `mode: mixedLanguageMode` | `payload_mixed: mixedLanguagePayload`, `ui_mixed: mixedLanguageUI` |

## `synthesis.js`

| Место | Замена |
|-------|--------|
| `validateInput` | `mixedLanguagePayload` |
| `buildFormData` | `mixedLanguagePayload` |

## Тесты

`tests/js/validation.test.js`, `tests/e2e/fileUpload.test.js`: поле `mixedLanguagePayload` (или `mixed: true` в helper → маппится на payload).

# SaluteSpeech Standard — R2.3 DOM Selector Audit

## Scope Lock

- Goal: сверить JS-селекторы с новым упрощённым DOM и убрать остатки legacy-привязок.
- Editable files: `static/js/app.js`, `docs/SALUTESPEECH_R2_3_DOM_SELECTOR_AUDIT.md`.
- Done criteria: таблица соответствия селекторов + удалены устаревшие обработчики/вызовы для вырезанных блоков.

## Selector Table (ключевые изменения)

| Файл | Селектор | Элемент существует? | Действие |
|---|---|---|---|
| `static/js/app.js` | `.language-option` | Нет (языковые кнопки удалены из UI) | Оставлен безопасный `querySelectorAll` (пустой список), логика не падает |
| `static/js/app.js` | `#batchModeCheckbox` / `#batchModeHint` | Нет | Удалён обработчик `change` |
| `static/js/app.js` | `#cleanupFilesBtn` | Нет | Удалена зависимость в `canBeBlocked` диагностике |
| `static/js/app.js` | `[data-quality-preset]` | Нет | Удалены ручные биндинги/переборы на несуществующие preset-кнопки |
| `static/js/app.js` | `#enVoiceNotice` | Нет | Удалено обновление `hidden` для legacy notice |
| `static/js/app.js` | `#qualityPresetSection` | Нет | Удалён `flashQualityPresetSection()` и вызовы |
| `static/js/app.js` | `#voiceSelectRu` / `#voiceSelectEn` / `#headerEnToggle` | Да | Новый основной путь выбора голосов в header |
| `static/js/modules/history.js` | `#historyCount` / `#unifiedHistoryList` | Да | Рабочая упрощённая история + undo |
| `static/js/modules/synthesis.js` | `input[name="outputType"]:checked` | Да (hidden radio) | Оставлено для payload-совместимости |

## Applied Diff (R2.3)

- Удалены устаревшие биндинги для batch-mode.
- Удалены устаревшие биндинги для preset-карточек и их визуального flash-эффекта.
- Удалена legacy-проверка `cleanupFilesBtn` в диагностике disabled-click.
- Удалено обращение к `enVoiceNotice` (элемент вырезан из DOM).

## Result

- JS и DOM синхронизированы для текущего упрощённого экрана.
- Остались только безопасные null-tolerant обращения к скрытым compatibility-полям.

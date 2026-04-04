# SaluteSpeech Standard — Safe Refactor Backlog

## Scope Lock

- Goal: зафиксировать безопасный порядок техдолг-рефактора после завершения UI-спринта.
- Editable files: `docs/SALUTESPEECH_SAFE_REFACTOR_BACKLOG.md`
- Done criteria: список шагов с приоритетом и рисками.

## P0 (безопасно, делать первым)

1. Изолировать compatibility-слой в шаблоне (готово: `#compatLayer`).
2. Убрать мёртвые селекторы в `app.js`, которые всегда пустые (`.language-option` и похожие).
3. Отвязать onboarding от старых селекторов (`.voice-pill`) на новые `select`/пиллы.

## P1 (после smoke-прогонов)

1. Разбить `app.js` на:
   - `voiceController`,
   - `synthesisUiController`,
   - `healthController`.
2. Вынести inline script из `premium_index.html` в отдельный модуль.
3. Удалить неиспользуемые CSS-блоки из `premium-main.css`, которые относятся к удалённым секциям.

## P2 (опционально)

1. Перевести helper-функции на JSDoc + `@ts-check`.
2. Добавить ESLint правила на dead selectors / unused ids.
3. Ввести canary e2e main-flow в отдельном файле.

## Риски

- Слишком раннее удаление compatibility-элементов может сломать старые ветки логики в `app.js`.
- Рекомендуемый подход: удалять только после отдельного smoke-чеклиста (`textarea -> select voice -> synth -> history`).

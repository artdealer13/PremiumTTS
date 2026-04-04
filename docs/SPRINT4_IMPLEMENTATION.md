# Sprint 4 — product-level (реализация)

| Промпт | Реализация |
|--------|------------|
| **P0.1** | Синтез: сразу 5% + «Подключаюсь…», через 0.5 с → 10% + «Обрабатываю текст…»; прогресс &lt;15% не перекрывается строкой фрагментов; загрузка файла: «Загружаю файл…» в textarea. |
| **P0.2** | Блок `#audioWaitingBlock` + shimmer до готового blob; `playAudio` скрывает ожидание. Полноценный MediaSource/streaming не добавлялся (нужна поддержка бэкенда). |
| **P0.3** | `static/css/sprint4-product.css`: кнопки, карточки, прогресс, toast, модалки, prefers-reduced-motion. |
| **P1.1** | `modules/shortcuts.js`: Ctrl/Cmd+Enter, Esc, Ctrl+S, Ctrl+Shift+V; бейдж `#synthesisShortcutHint`. |
| **P1.2** | `modules/dragDrop.js`: overlay, drop текстовых файлов, paste файла из буфера. |
| **P1.3** | `modules/quickActions.js` + UI «Повторить», сохранение последнего синтеза, `applyQuickRepeatSnapshot`. Избранные голоса и dropdown «Недавние тексты» — в бэклог (частично). |
| **P2.1** | Кастомный плеер полный — не внедрён; расширен блок результата (ожидание, share). |
| **P2.2** | `shareUi.js` + кнопка «Поделиться» (`tryWebShareFile`, fallback clipboard). |
| **P2.3** | `#batchModeCheckbox`, `runBatchSynthesis()` — последовательный синтез фрагментов, последний blob в плеере. ZIP — не подключён (нужен JSZip). |
| **P3.1** | `settingsPersistence.js` + автосохранение speed/format/sampleRate, восстановление speed при старте. Полный снимок UI — можно расширить. |
| **P3.2** | `onboarding.js` — 3 шага, «Повторить обучение» в модалке горячих клавиш. |
| **P4.1** | `#offlineBar`, online/offline слушатели, toast при восстановлении. |
| **P4.2** | `synthesisErrorRecovery.js` + toasts с действием; интеграция в `synthesis.js`. |
| **P4.3** | Таблица сценариев: `docs/SPRINT4_USER_JOURNEYS.md`. |

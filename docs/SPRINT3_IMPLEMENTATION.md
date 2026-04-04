# Sprint 3 — стабильность (реализация)

| Спринт | Что сделано |
|--------|-------------|
| **S0.1** | `reader.js`: regex токенизации без `\p{}` (совместимость). |
| **S0.2** | `static/sw.js`: ранний `if (!request.url.startsWith('http')) return` + guard перед `cache.put`. |
| **S0.3** | `premium_index.html`: `mobile-web-app-capable` вместо deprecated `apple-mobile-web-app-capable`. |
| **S0.4** | `docs/SPRINT3_CONSOLE_CHECKLIST.md` |
| **S1.1** | Пустые голоса до API + fallback + `docs/S1.1_VOICE_CARDS_DIAGNOSTIC.md` |
| **S1.2** | `voicesLoading` + skeleton; таймаут 10 с + баннер и `#retryVoicesBtn` |
| **S1.3** | `docs/S1.3_PROGRESS_DOM_MAPPING.md` |
| **S2.1–S2.5** | CSS в `ui-visual-sprint.css`; HTML: пресет flat, danger zone, один бейдж, CTA + бейдж пресета под подписью, `btn-ghost` отмена, тема 🌙/☀️ |
| **S3.1** | try/catch инициализации модулей; `frontendHealth.modules` |
| **S3.2** | `validateBeforeSynthesis` + `applyValidationFailure` в `app.js`, вызов из `synthesis.js` |
| **S3.3** | `setProcessing` + таймаут 5 мин; исправлен конфликт `onProcessingStart` / `isProcessing` (синтез снова запускается) |
| **S3.4** | `docs/SPRINT3_REGRESSION_CHECKLIST.md` |

**Критический фикс:** убрано выставление `isProcessing` в обработчике submit до `handleSubmit` — раньше это блокировало синтез.

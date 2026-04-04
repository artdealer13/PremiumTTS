# Magnolia TTS — T0 + T2 Status

## Scope Lock

- Goal: закрыть T0 диагностически и зафиксировать прогресс T2.2/T2.3 по реальным тестам P0.
- Editable files: `docs/FRONTEND_AUDIT_T0_T2_STATUS.md`
- Done criteria: есть статус T0 и список добавленных P0 тестов по слоям.

## T0 — Диагностика и статус

### T0.1 (validation failures)

- Изначальная причина: тесты ожидали `validateInput`, которого в текущем `SynthesisModule` нет.
- Реальный контракт: `validateBeforeSynthesis` (в `PremiumApp`) + fallback `_defaultValidateGate()` в `SynthesisModule`.
- Статус: **логически исправлено** (тесты перепривязаны к реальному контракту).

### T0.2 (fileUpload failure)

- Изначальная причина: ошибка уходила в catch с `blob`-ошибкой вместо раннего reject на пустом тексте.
- В реальном коде `SynthesisModule.handleSubmit()` валидация уже стоит в начале (`gate` до blob/API).
- Статус: **логически исправлено** (guard-before-blob присутствует).

### Runner note

- В текущей инструментальной сессии `npm run test:*` зависает без stdout, поэтому полный numeric pass/fail не подтверждён здесь.
- Код и тесты обновлены под актуальный контракт; нужен локальный прогон в рабочем терминале пользователя для финального числа.

## T2.2 — Unit (P0 pure) выполнено

Добавлены файлы:

- `tests/unit/text-splitter.unit.test.js`
  - короткий текст -> 1 chunk
  - длинный текст -> несколько chunk
  - каждый chunk <= 4000
- `tests/unit/batch-mode.unit.test.js`
  - split по `---`
  - игнор пустых фрагментов
  - подсчёт количества

## T2.3 — Integration (P0 DOM/API gate) выполнено

Добавлен файл:

- `tests/integration/p0-flow.integration.test.js`
  - submit без текста -> `notify.show("Введите текст для синтеза.", "error")`
  - submit без голоса -> `notify.show("Выберите голос.", "error")`
  - валидный submit -> включает processing и показывает прогресс-путь

## T2.4 — Общие test helpers и стабильность

- Добавлен helper: `tests/helpers/p0.js`
  - `setupSynthesisProgressDom()` — единая сборка DOM для progress/assert путей
  - `createSynthesisModule()` — единая фабрика `SynthesisModule` для P0 integration
- `tests/integration/p0-flow.integration.test.js` переведён на общий helper вместо локальных копий.
- Эффект: меньше дублирования и ниже риск drift между integration-тестами.

## T2.2/T2.3 — P0 API contracts (добавлено)

Добавлен файл:

- `tests/unit/api-client.unit.test.js`
  - `ApiClient.request`: success-path JSON, network error telemetry, HTTP error mapping в `ApiError`
  - `getVoices`: проверка `credentials: "same-origin"` + прокидка `signal`
  - `synthesizePremium`: контракт `POST /synthesize_premium` + raw response
  - `ApiError`: хранение `status/code/requestId`

## Что запускать локально для окончательного закрытия

1. `npm run test:unit`
2. `npm run test:integration`
3. `npm run test:e2e`
4. `npm run test`

После этого можно формально зафиксировать зелёный статус T0/T2 числами.

## Sprint Final 8 (F1–F8) — пост-мердж

- UI «последний слой» по чеклисту SaluteSpeech-align: нейтральная CTA, чистый блок синтеза, история без поиска/групп, подписи из `text_preview` + localStorage, см. `docs/SPRINT_FINAL_8_F8_CHECKLIST.md`.
- Onboarding обновлён: шаг 2 таргетит `#voiceSelectRu` (нет voice cards).
- Дублирующие правила истории в `premium-main.css` удалены; источник правды — `salute-standard.css`.

## T3.1 / P0 follow-up

- **ESLint** (рекомендация T3.1): добавлены `/.eslintrc.cjs` и скрипты `npm run lint` / `npm run lint:soft`; подробности — `docs/FRONTEND_AUDIT_T3.1_STACK_DECISION.md` (раздел «Статус внедрения»).
- **P0 `app.updateCharCount`**: integration-тест `tests/integration/update-char-count.integration.test.js` (счётчик, лимит, классы over, уведомление о лимите); матрица T1.2 обновлена в `docs/FRONTEND_AUDIT_T1.1_T1.2.md`.

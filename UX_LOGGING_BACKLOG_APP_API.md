# UX Logging Backlog (app.js + api.js)

> Примечание: в текущей структуре проекта API-клиент расположен в `static/js/modules/api.js` (а не `static/js/api.js`).

| Событие | Где в коде (файл:строка, функция) | Что логировать (какие поля) | Какое решение это поможет принять |
|---|---|---|---|
| Клик по неработающей кнопке загрузки файла | `static/js/app.js` около `bindEvents()` (клики `uploadBtn`, `textFile`) | `event=dead_click_upload`, `element_id`, `text_len`, `reader_mode`, `language`, `ts` | Нужен ли срочный фикс загрузки/скрытие кнопки до восстановления логики |
| Клик по неработающему `termLayerToggle` | `static/js/app.js` около `bindEvents()` | `event=dead_click_term_layer`, `element_id`, `mixed_mode`, `reader_mode`, `ts` | Оставлять ли кнопку в UI или убирать/переносить в reader-mode |
| Клик по disabled-кнопке (уже есть, расширить payload) | `static/js/app.js` `bindEvents()`, блок `click_disabled_button` | + `reason_hint` (processing/no_text/no_voice), `is_processing`, `has_text`, `has_voice`, `route` | Какие состояния чаще блокируют пользователя и где не хватает объяснений |
| Rage click (уже есть, расширить) | `static/js/app.js` `bindEvents()`, блок `rage_click` | + `same_element_count`, `interval_ms`, `is_processing`, `last_toast_type`, `route` | На каких действиях пользователь «ломает» интерфейс кликами — приоритизация UX-подсказок |
| Синтез отменён пользователем | `static/js/modules/synthesis.js` `handleSubmit()`, ветка `AbortError` | `event=synthesis_cancelled`, `text_len`, `language`, `mixed_mode`, `elapsed_ms`, `stage` (before/after request) | Нужно ли делать более заметную кнопку/UX отмены или авто-ретраи |
| Брошенный синтез (уже есть) | `static/js/app.js` `reportAbandonedSynthesisIfAny()` | + `tab_hidden_duration_ms`, `was_processing`, `language`, `text_len_bucket` | Частота «бросаний» — нужно ли улучшать прогресс/ETA/обратную связь |
| Синтез неуспешен (уже есть) | `static/js/app.js` `onDone` / `submit catch` + `modules/api.js` `request()` | `api_status`, `api_code`, `request_id`, `human_error_key`, `voice`, `format`, `sample_rate` | Какие ошибки чаще всего, что чинить первым: авторизация, rate limit, неподдерживаемые голоса |
| Ошибка preview голоса | `static/js/app.js` `playVoicePreview()` catch | `event=preview_error`, `voice_id`, `language`, `api_status`, `request_id` | Нужно ли убрать preview для нестабильных голосов/языков |
| Переключение языка | `static/js/app.js` `setLanguage()` | `event=language_switch`, `from`, `to`, `selected_voice_before`, `selected_voice_after` | Какой язык основной, нужна ли перестройка дефолтов/порядка UI |
| Переключение mixed mode | `static/js/app.js` `toggleMixedMode()` | `event=mixed_mode_toggle`, `new_value`, `language`, `voice_ru`, `voice_en`, `text_has_mixed_chars` | Насколько режим востребован, стоит ли упрощать/прятать |
| Переключение Reader mode | `static/js/app.js` `bindEvents()`/`reader.toggle()` | `event=reader_mode_toggle`, `new_value`, `text_len`, `has_audio_ready` | Нужно ли менять вход в reader-mode и onboarding-подсказки |
| Раскрытие/сворачивание advanced-настроек | `templates/premium_index.html` `toggleAdvancedSettings()` (через frontend log endpoint) | `event=advanced_toggle`, `is_open`, `current_preset`, `language`, `session` | Если почти не открывают — выносить важные controls из аккордеона |
| Выбор голоса RU/EN | `static/js/app.js` `selectVoice`, `selectVoiceRu`, `selectVoiceEn` | `event=voice_selected`, `voice_id`, `lang`, `mode` (single/mixed), `previous_voice` | Какие голоса реально используются; кого оставить/скрыть в коротком списке |
| Пустая сетка голосов (skeleton fallback) | `static/js/app.js` `renderVoiceGrid()` ветка `list.length===0` | `event=voice_grid_empty`, `grid` (single/ru/en), `language`, `time_since_boot_ms` | Где реальные лаги/ошибки загрузки справочника голосов |
| API ошибка любого запроса (уже есть) | `static/js/modules/api.js` `request()` блок `!response.ok` | + `method`, `path`, `status`, `statusText`, `requestId`, `latency_ms`, `retryable` | Где bottleneck: конкретные endpoint-и и какие из них требуют retry/backoff |
| Сетевая ошибка до ответа (`fetch` throw) | `static/js/modules/api.js` `request()` обернуть fetch в try/catch | `event=api_network_error`, `method`, `path`, `error_name`, `error_message`, `online` (`navigator.onLine`) | Разделить проблемы сети и сервера; нужен ли offline UX |
| Длительные API-запросы | `static/js/modules/api.js` `request()` (тайминг) | `event=api_slow`, `path`, `latency_ms`, `status`, `payload_size_hint` | Какие запросы тормозят UX и где добавить индикаторы/декомпозицию |
| Cleanup/Delete подтверждения и исход | `static/js/modules/api.js` `cleanupFiles`, `deleteAllFiles` + вызов из app/history | `event=file_cleanup_action`, `action`, `confirmed`, `days`, `result_count`, `error` | Насколько опасные действия понятны; нужны ли доп. guardrails |
| Частые смены режима перед ошибкой | `static/js/app.js` агрегировать последние действия в буфер | `event=pre_error_journey`, `actions[]`, `final_error` | Понять «подозрительные» сценарии и UX-последовательности, ведущие к сбоям |

## Подозрительные сценарии (приоритет внедрения логов)

1. Пользователь 3+ раза кликает по `uploadBtn`/`termLayerToggle` и уходит со страницы.
2. `synthesis_started` есть, но за N секунд нет `synthesis_completed`/`synthesis_failed`.
3. Быстрые переключения `language` + `mixed_mode` + `voice` перед `api_error`.
4. Частые `voice not found` после выбора конкретного голоса.
5. Повторные `429` в одной сессии (признак отсутствия backoff UX).


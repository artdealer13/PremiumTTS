# Реализация premiumtts-ui-visual-sprint.md

## Файлы

| Файл | Назначение |
|------|------------|
| `docs/UI_VISUAL_AUDIT_V0.1.md` | Sprint V0.1 — аудит (диагностика) |
| `static/css/ui-visual-tokens.css` | Sprint V0.2 — дизайн-токены `:root` |
| `static/css/ui-visual-sprint.css` | V0.3–V2.2 — стили CTA, upload, reader, header, кнопки, voice v2 |
| `templates/premium_index.html` | Разметка: header, upload, synthesis hint, reader card, удалён delete all |
| `static/js/app.js` | Подсказка синтеза, server badge, reader без текста, voice-card-v2, playAudio анимация |
| `static/js/modules/synthesis.js` | V0.6 — скрытие прогресса: 3 с при успехе, не скрывать при ошибке |
| `static/js/modules/reader.js` | Убраны processTextBtn и лишние классы toggle |
| `static/js/modules/history.js` | Пустое состояние с иконкой |
| `docs/UI_VISUAL_SPRINT_CHECKLIST.md` | Регрессия V0.7 + V1.6 + V2.3 |
| `docs/UI_BUTTON_SYSTEM_V2.1.md` | Sprint V2.1 — таблица кнопок и классов |

## Не автоматизировано полностью

- **V0.5** — реализовано: `toggleAdvancedSettings()` в `premium_index.html` (rAF + `scrollHeight`), без фиксированных 500px в CSS.
- **V1.3** — удаление одной строки файла без отдельного API не реализовано (только cleanup и confirm-modal).
- **Пер-пинг css_v** для новых CSS: в шаблоне используется тот же `{{ css_v }}`, что и для `premium-main.css`.

## Подключение стилей

В `premium_index.html`: `ui-visual-tokens.css` → `premium-main.css` → `ui-visual-sprint.css`.

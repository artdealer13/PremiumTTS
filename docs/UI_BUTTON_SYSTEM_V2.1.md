# Кнопки страницы — классы (Sprint V2.1)

| Элемент | ID / селектор | Класс системы |
|---------|----------------|---------------|
| Синтез | `#synthesisBtn` | `btn-primary` + `synthesis-btn` |
| Отмена синтеза | `#cancelBtn` | `btn-secondary` |
| Загрузка файла | `#uploadBtn` | `btn-secondary` + `upload-btn--quiet` |
| Скачать аудио | `#audioDownloadBtn` | `btn-secondary` + `audio-download-btn` |
| Пример голоса | `.voice-preview-btn` | `btn-secondary` (в `app.js`) |
| Очистка файлов 7+ дн. | `#cleanupFilesBtn` | `btn-danger-outline` |
| Вкладки истории | `.unified-tab` | `btn-secondary-outline` |
| Reader | `#readerModeToggle` | `reader-entry-card` (карточка, не pill) |
| Frontend health | `#frontendHealthBtn` | свой стиль (мелкий chip) |
| Помощь «?» | `.help-button` | legacy |
| Тема | `.theme-toggle-btn` | legacy |
| Пресеты качества | `.preset-card` | карточки выбора, не pill-кнопки |
| Модал горячих клавиш | `.close-modal` | legacy |
| Модал подтверждения | `#confirmCancelBtn` | `action-btn` (нейтральный) |
| Модал подтверждения | `#confirmOkBtn` | `action-btn` + rose (деструктивное подтверждение) |

Дополнительно: утилиты в `static/css/ui-visual-sprint.css` — `.btn-primary`, `.btn-secondary`, `.btn-danger-outline`, `.btn-ghost`.

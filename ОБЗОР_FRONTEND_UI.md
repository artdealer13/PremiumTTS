# Структурный обзор фронтенда — PremiumTTS
**Дата:** 2026-03-19 | Только анализ, без изменений

---

## 1. Секции страницы (сверху вниз)

```
[Шапка]         header — логотип + subtitle
[Форма #ttsForm]
  ├─ Выбор языка          (RU / EN кнопки-таблетки)
  ├─ Смешанный режим      (тоггл mixToggle)
  ├─ Текст для синтеза    (textarea + загрузка файла + счётчик + слой терминов + прогресс)
  ├─ Выбор голоса         (singleVoiceSection / dualVoiceSection)
  ├─ Настройки аудио      (аккордеон: пресет + формат + частота + скорость + эмоция + стиль + SSML)
  ├─ Вариант результата   (radio: Единый / Отдельные части)
  └─ Кнопки синтеза       (Синтезировать | Режим чтения | Обработать текст [hidden])
[audioSection]    плеер + скачать (hidden до синтеза)
[readerPanel]     режим чтения: preview + highlight-player (hidden)
[Статистика]      Моя статистика (userStats)
[История]         Моя история синтезов (myHistoryList)
[Файлы]           Все файлы на сервере (filesList + очистка)
[Modal]           shortcutsModal — горячие клавиши (?)
[Floating btn]    help-button (?)
```

---

## 2. Таблица элементов UI

| Элемент UI | Назначение | Идентификатор | Видимость по умолчанию | Комментарий |
|-----------|-----------|---------------|----------------------|-------------|
| Кнопка темы | Тёмная / светлая тема | `.theme-toggle-btn` | Видим | inline `onclick`, нет JS в app.js |
| Переключатель RU/EN | Выбор языка синтеза | `.language-option` | Видим | Работает через `setLanguage()` |
| `mixToggle` | Вкл/выкл смешанный режим | `#mixToggle` | Видим | Это div-тоггл, не checkbox |
| `uploadBtn` | Загрузить .txt/.md/.docx | `#uploadBtn` | Видим | **Нет JS-обработчика** — кнопка мёртвая |
| `textFile` | Input[file] для загрузки | `#textFile` | Скрыт (hidden) | **Нет JS-обработчика** — файл не читается |
| `text` | Основной textarea | `#text` | Видим | Работает |
| `charCount` / `lengthBar` | Счётчик символов + индикатор длины | `#charCount`, `#lengthBar` | Видим | **Нет JS-обработчика** — всегда показывает «0» |
| `termLayerToggle` | Подсветить EN-слова в тексте | `#termLayerToggle` | Видим | **Нет JS-обработчика** — кнопка мёртвая |
| `termLayerPreview` | Контейнер подсветки терминов | `#termLayerPreview` | Скрыт | **Нет JS-обработчика** — никогда не показывается |
| `progressSection` | Прогресс для больших текстов | `#progressSection` | Скрыт | Работает (synthesis.js showProgress) |
| `progressFill` / `progressText` | Полоска и текст прогресса в HTML | `#progressFill`, `#progressText` | Скрыт | **Нет JS-обработчика** — JS пишет только в `progressPercent`, `currentChunk`, `totalChunks` |
| `estimatedTime` | «Оценка времени» | `#estimatedTime` | Скрыт | **Нет JS-обработчика** — никогда не обновляется |
| `singleVoiceSection` / `voiceGrid` | Выбор голоса (одиночный режим) | `#singleVoiceSection` | Видим | Работает |
| `dualVoiceSection` / `voiceGridRu` / `voiceGridEn` | Выбор голосов (смешанный режим) | `#dualVoiceSection` | Скрыт | Работает при mixToggle ON |
| `activeLangBadge` | Бейдж текущего языка | `#activeLangBadge` | Видим | Обновляется в `setLanguage()` |
| `enVoiceNotice` | Подсказка про John | `#enVoiceNotice` | Скрыт | Показывается при EN-языке |
| `qualityPreset` | Пресет настроек | `#qualityPreset` | Видим | Работает (исправлено) |
| `format`, `sampleRate`, `speed`, `emotion`, `style` | Настройки аудио | соотв. id | Скрыты (аккордеон) | Работают |
| `speedValue` | Текущее значение speed | `#speedValue` | Скрыт (аккордеон) | Обновляется через inline `oninput` (не JS-модуль) |
| `useSsml` | Checkbox SSML режима | `#useSsml` | Скрыт (аккордеон) | Работает |
| `synthesisBtn` | **Главное действие** — синтез | `#synthesisBtn` | Видим | Работает |
| `readerModeToggle` | Вкл/выкл Режим чтения | `#readerModeToggle` | Видим | Работает (reader.js toggle) |
| `processTextBtn` | Подсветка без синтеза | `#processTextBtn` | **Скрыт** | Показывается только при reader mode ON |
| `statusMessage` | Статус синтеза | `#statusMessage` | Пустой | Работает (NotificationCenter) |
| `audioSection` / `audioPlayer` | Плеер результата | `#audioSection` | Скрыт | Показывается после синтеза |
| `audioDownloadBtn` | Скачать аудио | `#audioDownloadBtn` | Скрыт | Работает |
| `audioFileSize` | Размер файла | `#audioFileSize` | Скрыт | Обновляется в `playAudio()` |
| `readerPanel` | Панель Режима чтения | `#readerPanel` | Скрыт | Показывается при reader mode ON |
| `readerPreview` | Preview текста (до синтеза) | `#readerPreview` | Видим внутри panel | Работает |
| `readerPlayerContainer` | HighlightPlayer (после синтеза) | `#readerPlayerContainer` | Видим внутри panel | Работает |
| `readerStats` | Статистика слов/времени | `#readerStats` | Видим внутри panel | Работает |
| `userStats` | Статистика по сессии | `#userStats` | Видим | Загружается /api/stats |
| `myHistoryList` | История синтезов | `#myHistoryList` | Видим | Загружается /api/history |
| `filesList` | Все файлы на сервере | `#filesList` | Видим | Загружается /files |
| `cleanupFiles(7)` | Удалить файлы старше 7 дней | inline onclick | Видим | `window.confirm` блокирует |
| `deleteAllFiles()` | Удалить все файлы | inline onclick | Видим | `window.confirm` блокирует |
| `help-button` | Открыть горячие клавиши | `.help-button` | Видим (floating) | inline onclick |
| `shortcutsModal` | Модальное окно горячих клавиш | `#shortcutsModal` | Скрыт | inline onclick/keydown ? |

---

## 3. Проблемные точки

### 3.1 Мёртвые элементы (в HTML, но нет JS-обработчика)

Это главный результат аудита — **7 элементов в HTML полностью неработоспособны**:

| Элемент | Проблема |
|---------|---------|
| `#uploadBtn` + `#textFile` | Кнопка «Загрузить файл» видима, но клик ничего не делает. `textFile` (input[file]) не открывается, файл не читается. Регрессия — JS был удалён при рефакторинге |
| `#charCount` + `#lengthBar` | Счётчик «0 / 50000» и полоска длины всегда пустые. Обработчик `input` на textarea не назначен |
| `#termLayerToggle` + `#termLayerPreview` | Кнопка «Слой терминов» — клик ничего не делает. Preview никогда не показывается |
| `#progressFill` + `#progressText` | JS обновляет `progressPercent`, `currentChunk`, `totalChunks`, но не `progressFill.style.width` и `progressText`. Полоска прогресса визуально не двигается |
| `#estimatedTime` | «Оценка времени...» — никогда не обновляется |

---

### 3.2 Потенциально лишние / дублирующие элементы

| Элемент | Дублирует | Вывод |
|---------|----------|-------|
| `#termLayerToggle` («Слой терминов») | `#readerModeToggle` → `readerPreview` | Оба показывают подсветку EN-слов в тексте. `termLayer` — локальная подсветка в textarea, `readerPreview` — в отдельном блоке. Цель одна, пользователь не понимает разницы |
| `#processTextBtn` («Обработать текст») | `#synthesisBtn` в reader mode | При активном reader mode «Синтезировать» тоже строит preview через `runReaderMode`. «Обработать текст» делает то же без аудио. Разница неочевидна |
| `#myHistoryList` (история сессии) | `#filesList` (все файлы) | Два раздела истории подряд. Для личного проекта на одного пользователя — избыточно, интерфейс дублирует данные |
| `#activeLangBadge` в заголовке voiceGrid | `.language-option.active` в шапке формы | Оба показывают текущий язык — один как бейдж, другой как активная кнопка |

---

### 3.3 Действия, спрятанные слишком глубоко

| Действие | Путь к нему | Проблема |
|---------|------------|---------|
| **Настройки аудио** (формат, частота, скорость, эмоция, стиль, SSML) | Клик по заголовку «Расширенные настройки» → аккордеон | Нормально для advanced, но пресет (`qualityPreset`) тоже скрыт — а он самое простое управление |
| **Режим чтения** при первом визите | Кнопка есть, но панель пустая до нажатия «Обработать текст» или синтеза | Неочевидно что делать после включения |
| **Скорость речи** | Внутри аккордеона | Базовый параметр — в два клика |
| **Очистка файлов** | Скроллить вниз к разделу «Все файлы» | Находится далеко от остального управления |

---

### 3.4 Визуально похожие, но разные по функции

| Пара элементов | Внешний вид | Функциональная разница |
|---------------|------------|----------------------|
| `synthesisBtn` (submit) vs `readerModeToggle` (toggle) | Оба — кнопки с иконкой и текстом | Один запускает необратимое действие (HTTP-запрос), другой переключает состояние UI. Но выглядят как равнозначные действия |
| `mixToggle` (div-тоггл) vs `useSsml` (checkbox) | Разный визуальный стиль | Оба — binary on/off, но разный UX-паттерн для одинакового типа контрола |
| `.language-option` RU/EN кнопки vs `mixToggle` | Разный стиль | Оба меняют режим синтеза, но выглядят по-разному и стоят в разных секциях |
| `cleanupFiles` (orange) vs `deleteAllFiles` (rose) | Цвет отличается, кнопки рядом | Оба удаляют файлы. Новый пользователь не сразу понимает разницу без чтения текста |
| `readerPreview` vs `termLayerPreview` | Оба — блок с подсвеченным текстом | Оба рендерят HTML со span-тегами на слова. Пользователь видит два похожих блока в разных местах страницы |

---

## 4. Итоговая карта регрессий

```
КРИТИЧНО (функционал сломан):
  ✗ uploadBtn / textFile  — загрузка файлов не работает
  ✗ charCount / lengthBar — счётчик символов не работает
  ✗ termLayerToggle       — кнопка мёртвая

ВЫСОКИЙ ПРИОРИТЕТ (UX деградация):
  ⚠ progressFill + progressText — прогресс-бар не движется визуально
  ⚠ estimatedTime — статичная заглушка
  ⚠ qualityPreset в аккордеоне — самый быстрый контрол спрятан

СРЕДНИЙ (дублирование / запутанность):
  ~ termLayer дублирует readerPreview
  ~ myHistoryList и filesList дублируют друг друга
  ~ activeLangBadge дублирует language-option
```

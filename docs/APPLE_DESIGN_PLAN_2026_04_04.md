# Magnolia TTS — Apple-Level Design Overhaul
**Дата:** 2026-04-04  
**Подход:** Human Interface Guidelines × минимализм × элитарный рабочий инструмент  
**Принципы:** Clarity · Deference · Depth · Negative Space · Single Accent

---

## 1. Новый вектор продукта

> **Magnolia TTS — элитарный учебный инструмент синтеза и синхронного чтения RU/EN текстов, построенный на принципах Apple HIG: один поток, нулевой визуальный шум, результат как центр экрана.**

---

## 2. Что остаётся как главные особенности

### Ось A — Bilingual Synthesis
**Как будет выглядеть в Apple-стиле:**  
Не чекбокс «mixed mode» — а тихий inline-бейдж под textarea: «RU · EN» с точкой-индикатором автоопределения. Включается одним нажатием. Визуально: `pill` 28px высота, `backdrop-filter: blur(12px)`, единственная анимация — плавное появление EN-dropdown без прыжков.

### Ось B — Reader Mode
**Как будет выглядеть в Apple-стиле:**  
Reader Mode — не отдельная секция после аудио, а **трансформация карточки результата**. После синтеза карточка раскрывается вниз: сверху аудио-контролы (минималистичные, без градиентов), снизу — текст с пословной подсветкой.  
- Активное слово: `background: rgba(124, 106, 240, 0.18)` + `border-bottom: 1.5px solid rgba(124,106,240,0.5)` — один accent-цвет, никаких жёлтых/синих языковых градиентов  
- Кнопка play: 40×40px, `background: rgba(255,255,255,0.08)`, `backdrop-filter: blur(8px)`, иконка ▶ белая, `border: 1px solid rgba(255,255,255,0.12)` — как кнопка в macOS Quick Look  
- Прогресс-бар: высота 2px (не 6px), `background: rgba(255,255,255,0.08)`, заполнение `--mag-accent`

### Ось C — Result Card (центр внимания)
**Как будет выглядеть в Apple-стиле:**  
Карточка результата — не параграф текста, а structured data card в стиле iOS Share Sheet:
```
┌─────────────────────────────────────────────┐
│  ● Готово          jane · RU · MP3 · 48kHz  │
│ ─────────────────────────────────────────── │
│  [▶]  ════════════════════░  1:24 / 1:47    │
│       Синтез завершён · 0.8x · 2.3 MB       │
│                                             │
│  [Читать]              [↓ Скачать]          │
└─────────────────────────────────────────────┘
```
Статус-индикатор слева: `●` меняет цвет: серый (idle) → янтарный пульс (processing) → зелёный (success) → красный (error). Никаких градиентных заголовков. Только данные.

---

## 3. Что выкидываем полностью

### Немедленно (до первого коммита)

| Что | Файл / место | Чем заменить |
|-----|-------------|--------------|
| `.bg-animation` — animated radial gradient background | `premium-main.css:71–97` | Убрать совсем. Фон — `#000000`. |
| `.main-card:hover { transform: translateY(-2px) }` | `premium-main.css:257–262` | Только `box-shadow` transition, без `transform` |
| `.theme-toggle-btn:hover { transform: scale(1.1) rotate(20deg) }` | `premium-main.css:216–219` | `opacity: 0.7` hover, без rotation |
| `--primary-gradient` везде на тексте (`-webkit-text-fill-color: transparent`) | `premium-main.css:174–184`, `templates/premium_index.html:249–251` | Плоский `color: var(--mag-text-1)` |
| Gradient на `.btn-play` в Reader | `highlight-player.css:22–33` | Flat translucent button |
| Gradient на `.progress-fill` в Reader | `highlight-player.css:54–60` | Solid `--mag-accent` |
| Gradient scrollbar в Reader | `highlight-player.css:162–168` | Убрать кастомный scrollbar совсем |
| `box-shadow: 0 20px 40px rgba(0,0,0,0.3)` на main-card | `premium-main.css:250` | `0 1px 0 rgba(255,255,255,0.06)` (Apple hairline) |
| `#compatLayer` — hidden section с legacy inputs | `templates/premium_index.html:163–204` | Перенести нужные inputs как `type="hidden"` прямо в `<form>` |
| `app/yandex_client.py.backup` | `app/` | Удалить |
| `salute-standard.css` — 493 строки стилей истории | Слить в `premium-main.css` в секцию `/* History */` |

### Заморозить / не показывать на защите

| Что | Статус |
|-----|--------|
| Batch mode UI (`#batchModeRow`) | Убрать из DOM |
| Onboarding overlay | Отключить вызов `startOnboardingFlow()` в `app.js` |
| Web Share (`shareUi.js`) | Оставить код, убрать кнопку из UI |

---

## 4. Новый дизайн главного экрана

### Структура (сверху вниз)

```
╔═══════════════════════════════════════════╗
║  Magnolia                        🌙  ⚙    ║  ← Header: 44px, hairline bottom
╠═══════════════════════════════════════════╣
║                                           ║
║  [jane ▾]  [· EN ▾]  auto               ║  ← Voice row: inline, 34px selects
║                                           ║
║  ┌─────────────────────────────────────┐  ║
║  │  Введите текст для синтеза...       │  ║  ← Textarea: 160px min, no border-radius jump
║  │                                     │  ║
║  │                                     │  ║
║  └─────────────────────────────────────┘  ║
║                                           ║
║  Нейтральный  · 0.8x · 1.0x · 1.2x  0/∞ ║  ← Pills row: 24px height, monospace counter
║                                           ║
║  ⚠ Обнаружен EN-текст: включите EN-голос ║  ← Preflight: inline, amber, только когда нужен
║                                           ║
║  ┌─────────────────────────────────────┐  ║
║  │  Синтезировать                      │  ║  ← Primary CTA: full-width pill, 48px
║  └─────────────────────────────────────┘  ║
║                                           ║
╠═══════════════════════════════════════════╣
║                                           ║
║  ● Готово  jane · RU · MP3              ║  ← Result card (появляется после синтеза)
║  ─────────────────────────────────────  ║
║  [▶]  ══════════════════░  1:24 / 1:47  ║
║                                           ║
║  [Читать]                  [↓ Скачать]  ║
║                                           ║
║  ▾ Текст с подсветкой (Reader Mode)      ║  ← Expandable, не отдельная секция
║    Метод gradient descent...             ║
║                                           ║
╠═══════════════════════════════════════════╣
║                                           ║
║  История  3                              ║  ← History: collapsible, compact
║  jane · RU · 12:04  "Метод gradient..."  ║
║  jane · EN · 11:58  "The main idea..."   ║
║                                           ║
╚═══════════════════════════════════════════╝
```

### Детали каждой зоны

**Header (44px)**
- Логотип: `Magnolia` — Inter 500, 15px, `color: var(--mag-text-1)`. Без градиента.
- Правый блок: theme toggle (emoji иконка 20px) + gear (⚙, открывает формат/частоту). Оба — `opacity: 0.5`, hover `opacity: 1`, transition `0.15s`.
- `border-bottom: 1px solid rgba(255,255,255,0.06)` — Apple hairline.
- `backdrop-filter: blur(20px) saturate(180%)` — «frozen glass» как macOS menu bar.

**Voice Row**
- Два `<select>` 150px/34px. Вместо стандартного select — styled custom select с `background: rgba(255,255,255,0.05)`, `border: 1px solid rgba(255,255,255,0.08)`, `border-radius: 8px`.
- EN dropdown появляется с `opacity: 0 → 1` + `max-width: 0 → 150px`, `overflow: hidden`, transition 200ms. Никаких прыжков layout.
- Индикатор «auto»: pill 22px, `background: rgba(48,209,88,0.12)`, текст `#30d158` — только когда autolang активен.

**Textarea**
- `background: rgba(255,255,255,0.03)`, `border: 1px solid rgba(255,255,255,0.07)`.
- Focus: `border-color: rgba(124,106,240,0.5)`, `box-shadow: 0 0 0 3px rgba(124,106,240,0.1)` — Apple focus ring.
- `border-radius: 12px`, `padding: 14px 16px`, `font-size: 15px`, `line-height: 1.6`.
- Placeholder: `rgba(245,245,247,0.28)` — едва виден, не конкурирует с контентом.

**Pills Row**
- 24px высота. `background: rgba(255,255,255,0.04)`, active: `background: rgba(124,106,240,0.16)`, `border: 1px solid rgba(124,106,240,0.3)`.
- Счётчик справа: `font-variant-numeric: tabular-nums`, Inter Mono-like, `rgba(245,245,247,0.32)`.

**Preflight Panel**
- `display: none` по умолчанию. Появляется только когда есть что предупредить.
- Стиль: `background: rgba(255,159,10,0.08)`, `border: 1px solid rgba(255,159,10,0.2)`, `border-radius: 10px`, `padding: 10px 14px`. Иконка ⚠ `#ff9f0a`. Текст 13px.
- Никакого «Preflight-проверки» заголовка — сразу текст предупреждения.

**Primary CTA Button**
- Full width, `height: 48px`, `border-radius: 12px`.
- Состояние idle: `background: rgba(124,106,240,0.9)`, `color: #fff`, `font-weight: 600`, `font-size: 15px`.
- Hover: `background: rgba(124,106,240,1.0)`, `box-shadow: 0 4px 16px rgba(124,106,240,0.35)`. Transition 150ms.
- Processing: кнопка становится `opacity: 0.6`, label меняется на «Синтез...», появляется inline spinner (CSS-only, 14px) слева.
- Никакого отдельного cancel button рядом — cancel внутри той же кнопки (×) при processing.

**Result Card**
- Появляется с `opacity: 0 → 1` + `translateY(8px → 0)`, 300ms ease-out. Не «выпрыгивает».
- `background: rgba(255,255,255,0.04)`, `border: 1px solid rgba(255,255,255,0.08)`, `border-radius: 16px`, `padding: 20px`.
- Статус-точка `●`: CSS переменная цвета, анимация pulse только при processing (не при idle/success).
- Мета-строка: Inter 13px, `rgba(245,245,247,0.56)` — голос · язык · формат · размер файла через `·`.
- Аудиоплеер: нативный `<audio controls>` с CSS-кастомизацией — либо кастомный минималистичный player 40px высотой.
- Две кнопки действий: «Читать» и «↓ Скачать» — secondary style, `border: 1px solid rgba(255,255,255,0.1)`, `border-radius: 8px`, 34px. Никаких иконок Font Awesome там, где достаточно Unicode.

**Reader Mode (expandable)**
- Не отдельная `<section>` — `<details>`-паттерн или JS-controlled expand внутри result card.
- При раскрытии: плавный `max-height: 0 → 600px`, 350ms ease. Текст появляется через `opacity: 0 → 1` 200ms delay.
- Активное слово: ОДИН стиль, независимо от языка: `background: rgba(124,106,240,0.18)`, `border-bottom: 1.5px solid rgba(124,106,240,0.5)`. Убрать жёлтый/синий RU/EN split — это визуальный шум.

**History**
- Заголовок `История · 3` — Inter 13px, `rgba(245,245,247,0.4)`. Не h3, не жирный.
- Каждый элемент: 52px высота, `border-bottom: 1px solid rgba(255,255,255,0.05)`. Hover: `background: rgba(255,255,255,0.03)`.
- Левая часть: голос + язык + время (13px, muted). Правая часть: первые 60 символов текста (13px, primary).
- Кнопка воспроизведения: ▶ иконка 28px, появляется только при hover на строке.

---

## 5. Обновлённый план перестройки

### Этап 1 — 48 часов: Apple Clean Purge

**Цель:** убрать всё, что выдаёт «студенческую» работу с первого взгляда.

**Приоритет 1 — CSS tokens (2 часа):**

Создать `static/css/magnolia-tokens.css` — заменяет `ui-visual-tokens.css`:
```css
:root {
    --mag-bg:        #000000;
    --mag-surface-1: rgba(255,255,255,0.04);
    --mag-surface-2: rgba(255,255,255,0.07);
    --mag-surface-3: rgba(255,255,255,0.11);
    --mag-border:    rgba(255,255,255,0.08);
    --mag-border-hi: rgba(255,255,255,0.14);
    --mag-text-1:    #f5f5f7;
    --mag-text-2:    rgba(245,245,247,0.56);
    --mag-text-3:    rgba(245,245,247,0.28);
    --mag-accent:    #7c6af0;
    --mag-accent-bg: rgba(124,106,240,0.12);
    --mag-accent-border: rgba(124,106,240,0.3);
    --mag-success:   #30d158;
    --mag-warning:   #ff9f0a;
    --mag-error:     #ff453a;
    --mag-radius-sm: 8px;
    --mag-radius-md: 12px;
    --mag-radius-lg: 16px;
    --mag-blur:      blur(20px) saturate(180%);
}
```

**Приоритет 2 — убрать анимированный фон (30 мин):**  
В `premium-main.css`: удалить `.bg-animation`, `.bg-animation::before`, `@keyframes float`.  
В `templates/premium_index.html`: удалить `<div class="bg-animation"></div>`.  
Заменить `body { background: var(--dark-bg) }` на `body { background: #000000 }`.

**Приоритет 3 — убрать transform-анимации на hover (30 мин):**  
- `.main-card:hover` — убрать `transform: translateY(-2px)`, оставить только `border-color` и `box-shadow` transition.
- `.theme-toggle-btn:hover` — убрать `transform: scale(1.1) rotate(20deg)`, заменить на `opacity: 0.7`.
- `.preset-card:hover` — убрать `transform: translateY(-1px)`.
- `.upload-btn:hover` — убрать `transform: translateY(-1px)`.

**Приоритет 4 — убрать gradient text (1 час):**  
Все места с `-webkit-text-fill-color: transparent` + `background-clip: text` — заменить на `color: var(--mag-text-1)`.  
Главные места:
- `.logo` в `premium-main.css:174`
- `<span class="bg-gradient-to-r from-indigo-200 to-purple-200 bg-clip-text text-transparent">` в `premium_index.html:251`

**Приоритет 5 — удалить мусор (30 мин):**
- `app/yandex_client.py.backup` — `rm`
- `#compatLayer` в HTML — перенести `<input type="hidden">` прямо в `<form>`, убрать section

**Приоритет 6 — Reader Mode highlight (1 час):**  
В `highlight-player.css` заменить все цветовые правила:
```css
/* Вместо gradient play button */
.highlight-player .btn-play {
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.12);
    backdrop-filter: blur(8px);
}
/* Вместо gradient progress */
.highlight-player .progress-fill {
    background: var(--mag-accent, #7c6af0);
}
/* Единый highlight — без RU/EN split */
.highlight-player .text-display .word.active {
    background: rgba(124,106,240,0.18);
    border-bottom-color: rgba(124,106,240,0.5);
    color: inherit;
}
.highlight-player .text-display .word.lang-ru.active,
.highlight-player .text-display .word.lang-en.active {
    /* reset language-specific overrides */
    background: rgba(124,106,240,0.18);
    color: inherit;
    border-bottom-color: rgba(124,106,240,0.5);
}
```

**Проверка Этапа 1:**
```bash
./scripts/safe_check.sh
```
Открыть приложение, открыть DevTools → Elements. Не должно быть:
- `bg-animation` div
- `#compatLayer` section
- gradient text на заголовках

---

### Этап 2 — 4–6 дней: Premium Polish

**Цель:** довести каждый компонент до Apple-level качества.

**2.1 — Header (1 день):**
```css
.header {
    position: sticky;
    top: 0;
    z-index: 100;
    height: 44px;
    background: rgba(0,0,0,0.72);
    backdrop-filter: var(--mag-blur);
    -webkit-backdrop-filter: var(--mag-blur);
    border-bottom: 1px solid rgba(255,255,255,0.06);
}
```
Логотип: убрать Font Awesome иконки из header, оставить только текст `Magnolia`.

**2.2 — Textarea + Voice Row (1 день):**
- Voice selects: кастомный CSS поверх нативного `<select>`, не переписывать на custom dropdown (риск).
- Textarea focus ring: одна переменная `--mag-focus-ring: 0 0 0 3px rgba(124,106,240,0.12)`.

**2.3 — Primary Button (полдня):**
Убрать классы `.synthesis-btn--quiet.synthesis-btn--neutral-cta` — заменить на единый `.btn-primary`:
```css
.btn-primary {
    width: 100%;
    height: 48px;
    border-radius: var(--mag-radius-md);
    background: var(--mag-accent);
    color: #fff;
    font-size: 15px;
    font-weight: 600;
    letter-spacing: -0.01em;
    border: none;
    cursor: pointer;
    transition: background 0.15s, box-shadow 0.15s, opacity 0.15s;
}
.btn-primary:hover {
    box-shadow: 0 4px 16px rgba(124,106,240,0.35);
}
.btn-primary:active {
    opacity: 0.85;
    box-shadow: none;
}
.btn-primary:disabled {
    opacity: 0.38;
    cursor: not-allowed;
}
```

**2.4 — Result Card (1 день):**  
Написать CSS для `.result-card` как описано в пункте 4. Статус-индикатор — CSS-only, без JS для анимации:
```css
@keyframes status-pulse {
    0%, 100% { opacity: 1; }
    50%       { opacity: 0.4; }
}
.result-card__status-dot--processing {
    animation: status-pulse 1.2s ease-in-out infinite;
}
```

**2.5 — History (полдня):**  
Слить `salute-standard.css` в секцию `/* === History === */` в `premium-main.css`, удалить отдельный файл.

**2.6 — Preflight (полдня):**  
Убрать заголовок `<strong class="preflight-panel__title">Preflight-проверки</strong>` — заменить на inline предупреждение без label.

**2.7 — v3 статус (1 день, параллельно с дизайном):**  
Написать `docs/V3_STATUS.md` с Go/No-Go решением на основе `_should_use_v3()` логики.

---

### Этап 3 — до защиты: Финальная элитарная полировка

**Цель:** убрать «студенческие» ощущения в деталях.

**3.1 — Typography audit (2 часа):**  
Пройтись по всем `font-size` в CSS:
- Заголовки > 20px — проверить `letter-spacing: -0.02em`
- Все `font-weight: 700` → `font-weight: 600` (Apple никогда не использует 700 в UI)
- `line-height: 1.68` в body → `line-height: 1.5` (компактнее, профессиональнее)

**3.2 — Spacing consistency (1 час):**  
Проверить отступы через CSS variables — не должно быть магических цифр типа `margin: 37px` или `padding: 1.35rem`.

**3.3 — Remove Font Awesome в критических местах (1 час):**  
`<i class="fas fa-volume-up">` в result card заголовке — заменить на Unicode `♪` или убрать совсем. FA-иконки допустимы в истории для ▶, но не в центральных элементах.

**3.4 — Анимация появления result card:**  
```css
@keyframes card-enter {
    from { opacity: 0; transform: translateY(8px); }
    to   { opacity: 1; transform: translateY(0); }
}
.result-card--entering {
    animation: card-enter 0.3s cubic-bezier(0.2, 0, 0, 1) forwards;
}
```
`cubic-bezier(0.2, 0, 0, 1)` — Apple's decelerate easing.

**3.5 — Демо-тексты и заморозка scope:**  
За 3 дня до защиты — заморозка. Только критические баги.

---

## 6. MVP для защиты в премиум-стиле

### Визуально должно быть идеальным

- [ ] Фон — `#000000`. Никаких анимированных градиентов.
- [ ] Один accent-цвет `#7c6af0` везде — в focus ring, active pills, progress, word highlight.
- [ ] Нет gradient text (нет `-webkit-text-fill-color: transparent` с градиентами).
- [ ] Нет `transform` при hover на карточках и кнопках — только shadow/border/opacity.
- [ ] Header: sticky, frosted glass, `44px`, hairline border.
- [ ] Primary button: `48px`, полная ширина, flat accent color, правильный disabled state.
- [ ] Result card появляется с анимацией `opacity + translateY`, не «моргает».
- [ ] Reader Mode highlight: единый цвет, не RU/EN split.

### Функционально должно работать

- [ ] Ввод текста → синтез → аудио без ошибок (RU, EN, mixed)
- [ ] Result card: голос · язык · формат · статус · предупреждения
- [ ] Reader Mode: play + пословная подсветка синхронно
- [ ] История: список → воспроизведение без потери контекста
- [ ] Preflight: предупреждение о mixed без EN-голоса ДО синтеза
- [ ] Go/No-Go по v3 зафиксирован в `docs/V3_STATUS.md`

---

## 7. Конкретные рекомендации по коду и CSS

### Порядок работы с файлами

| Приоритет | Файл | Действие |
|-----------|------|----------|
| 1 | `app/yandex_client.py.backup` | `rm` |
| 1 | `static/css/ui-visual-tokens.css` | Заменить на `magnolia-tokens.css` |
| 1 | `premium-main.css:71–97` | Удалить `.bg-animation` |
| 1 | `premium-main.css:254–262` | Убрать `transform` из `.main-card:hover` |
| 1 | `premium-main.css:216–219` | Убрать `rotate` из `.theme-toggle-btn:hover` |
| 1 | `highlight-player.css:22–168` | Заменить все gradient на flat |
| 1 | `templates/premium_index.html:163–204` | Убрать `#compatLayer` |
| 1 | `templates/premium_index.html:251` | Убрать gradient text |
| 2 | `premium-main.css` | Добавить `.btn-primary`, `.result-card`, `.status-dot` |
| 2 | `salute-standard.css` | Слить в `premium-main.css`, удалить файл |
| 3 | `premium-main.css` — typography | Аудит font-weight/letter-spacing |

### Именование CSS-классов

Перейти от sprint-именования (`synthesis-btn--quiet`, `synthesis-btn--neutral-cta`) к BEM без контекста спринта:

```
.btn-primary          ← основная CTA кнопка
.btn-secondary        ← вторичное действие
.btn-ghost            ← ghost/outline
.result-card          ← карточка результата
.result-card__meta    ← строка метаданных
.result-card__status-dot  ← цветная точка
.voice-row            ← остаётся (уже хорошо)
.preflight-alert      ← вместо preflight-panel
.history-list         ← вместо unifiedHistoryList стилей
.reader-panel         ← остаётся
.word                 ← остаётся в highlight-player
.word.active          ← единый active, без .lang-ru/.lang-en override
```

### Анимации — только три паттерна

```css
/* 1. Появление элемента */
@keyframes mag-enter {
    from { opacity: 0; transform: translateY(6px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* 2. Пульс статуса (processing only) */
@keyframes mag-pulse {
    0%, 100% { opacity: 1; }
    50%       { opacity: 0.35; }
}

/* 3. Spinner */
@keyframes mag-spin {
    to { transform: rotate(360deg); }
}
```

Никаких `float`, `bounce`, `rotate` на интерактивных элементах.

### Библиотеки — ничего нового не добавлять

| Потребность | Решение |
|-------------|---------|
| Waveform | Не нужен — 2px progress bar достаточно для Reader Mode. Waveform — overkill. |
| Иконки | Font Awesome уже подключён. Новые иконки — Unicode символы (▶ ↓ × ⚙). |
| Анимации | Чистый CSS — zero dependencies. |
| Tooltip | CSS-only через `[data-tooltip]::after` — без JS-библиотек. |

### Конкретный commit-порядок

```
git commit: "style: replace animated bg with static #000, remove transform hovers"
git commit: "style: unify accent to #7c6af0, remove gradient text"
git commit: "style: flatten Reader Mode player — no gradients"
git commit: "refactor: remove #compatLayer from HTML"
git commit: "chore: delete yandex_client.py.backup"
git commit: "style: Apple-level result card + status dot"
git commit: "style: merge salute-standard.css into premium-main.css"
```

---

## Итог

Три вещи, которые мгновенно переводят проект из «студенческого» в «профессиональный»:
1. **Чёрный фон без анимации** — мгновенный сигнал «здесь знают про negative space».
2. **Один accent-цвет вместо трёх** — coherence = mastery.
3. **Result card без декора** — данные говорят сами за себя, как в iOS.

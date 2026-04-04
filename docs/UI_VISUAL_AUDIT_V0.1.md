# Sprint V0.1 — Аудит визуальной системы (PremiumTTS)

Источник: `templates/premium_index.html`, `static/css/premium-main.css`, Tailwind `tailwind.min.css`.

## 1. Цвета (ключевые)

| Значение / var | Где | Роль | Конфликт |
|----------------|-----|------|----------|
| `#0a0b0f` / `--dark-bg` | body | bg | OK |
| `#161b22` / `--card-bg` | карточки | bg | OK |
| `#667eea` → `#764ba2` градиент | logo, CTA | accent + primary | Один градиент на logo и кнопке синтеза — **дублирование роли «главный акцент»** |
| `#58a6ff` / `--accent-blue` | upload (раньше), ссылки | secondary / accent | **Upload раньше выглядел как success/primary (синий/зелёный)** |
| `#3fb950` / `--success` | play-btn, статусы | success | То же зелёное семейство что и «успех» — **риск смешения с CTA** |
| `#f85149` / `--danger` | ошибки, danger zone | danger | OK |
| `slate-*` (Tailwind) | много блоков | смешение с CSS vars | **Два параллельных «языка» цвета: Tailwind slate vs --text-primary** |

**Минимум 3 конфликта:** (1) градиент на logo и на synthesis, (2) Tailwind + CSS variables, (3) зелёный success рядом с исторически зелёным upload.

## 2. Кнопки (основные)

| Текст | Фон / текст / border | Роль по смыслу | Замечание |
|-------|------------------------|----------------|-----------|
| Загрузить файл | `--accent-blue` / белый | secondary | **Выглядело как primary (яркая заливка)** |
| Синтезировать речь | градиент indigo/purple | primary CTA | OK |
| Режим чтения | indigo border/bg | secondary feature | OK |
| Удалить всё | `bg-rose-500` | destructive | **Очень агрессивно (заливка)** |
| Табы истории | outline | navigation | OK |

## 3. Отступы (паттерн)

| Зона | Наблюдение |
|------|------------|
| Секции `.form-section` | `margin-bottom: 2rem` в CSS + Tailwind `mt-6` в HTML — **смешение rem и utility** |
| Header | padding `2rem 0 3rem` — не кратно 8px сетке везде |
| Карточка main | единый `main-card`, внутри секции с разными `mb-3` / `mt-4` |

**Вывод:** единой сетки spacing-токенов до V0.2 не было; после V0.2/V2.2 — зафиксировать в коде.

## 4. Типографика

| Элемент | font | размер |
|---------|------|--------|
| body | Inter, system-ui | базовый ~16px |
| `.logo` | gradient text | 2.5rem bold |
| `.section-title` | — | ~1.1rem |
| Подписи `text-xs` | Tailwind | 12px |
| Аккордеон сводка | mixed | **разные веса без шкалы xs/sm/base** |

## Резюме

- **Система:** тёмная тема через `:root` + `[data-theme]`, градиентный CTA, Inter.
- **Хаос:** параллельно Tailwind slate + свои vars; несколько «primary» визуально (logo gradient = synthesis); upload/destructive без единой шкалы кнопок до спринтов V0.3 / V2.1.

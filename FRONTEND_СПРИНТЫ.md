# ПЛАН УЛУЧШЕНИЯ FRONTEND — 2 СПРИНТА
## Цель: выйти на уровень, которым можно гордиться

**Проект:** MAgNOlia TTS
**Дата составления:** 2026-03-17
**Горизонт:** 14 дней (2 × 7 дней)

---

## ТЕКУЩЕЕ СОСТОЯНИЕ: ДИАГНОСТИКА

### Критический баг #1 — кнопки «Удалить» не работают вообще

**Файл:** `templates/premium_index.html`, строки 439–441

```html
<!-- КАК НАПИСАНО СЕЙЧАС -->
<button onclick="app.cleanupFiles(7)">Удалить старше 7 дней</button>
<button onclick="app.deleteAllFiles()">Удалить все</button>
```

**Файл:** `static/js/app.js`, строка 223

```js
// КАК НАПИСАНО СЕЙЧАС
new PremiumApp();    // ← объект создан, но НИГДЕ не сохранён

// В БРАУЗЕРЕ:
// app.cleanupFiles(7)  →  ReferenceError: app is not defined
```

**Почему так получилось:** раньше был файл `premium-app.js` (удалён) с `window.app = new PremiumApp()`.
При переходе на модульную систему забыли добавить присвоение.

**Исправление — одна строка:**
```js
// static/js/app.js, строка 223
window.app = new PremiumApp();   // ← добавить window.
```

---

### Критический баг #2 — переключение на английский язык не отражается в форме синтеза

**Файл:** `static/js/app.js`, строка 150–165 (метод `setLanguage`)

```js
setLanguage(language) {
    if (!voices[language] || this.state.currentLanguage === language) return;
    // ← проверка voices[language] проходит (john есть)
    // ← state обновляется
    // ← кнопки перекрашиваются — всё выглядит нормально
}
```

**Файл:** `static/js/modules/synthesis.js`, строка 125–127 (метод `buildFormData`)

```js
} else {
    formData.append("voice", this.state.selectedVoice);   // ← отправляет "jane" (RU)
    formData.append("language", this.state.currentLanguage); // ← отправляет "en-US"
}
```

**Что происходит:**
1. Пользователь выбрал RU — голос `jane` в `selectedVoice`
2. Нажал кнопку EN — `selectedVoice` автоматически меняется на `john` (OK)
3. Голосовая сетка перерисовывается — показывает только John (1 карточка)
4. Пользователь думает: «в английском только один голос? это сломано?» — **нет UX-подсказки**
5. Синтез отправляет `voice=john, language=en-US` — технически верно, но пользователь не уверен

**Настоящая проблема:** в английском режиме только 1 голос (`john`). Это не баг кода —
это баг UX. Пользователь видит пустую почти сетку и не понимает, нормально ли это.

**Файл:** `app/voice_manager.py`, строка 23
```python
"en-US": {"john": "john"},   # единственный EN-голос
```

---

### Высокий баг #3 — Tailwind CDN вызывает мерцание при загрузке

**Файл:** `templates/premium_index.html`, строка 13

```html
<script src="https://cdn.tailwindcss.com"></script>
<!-- CDN-версия Tailwind v3 в Play CDN режиме:
     - Скачивает 357 KB JavaScript
     - Парсит весь HTML в поиске классов
     - Генерирует CSS на лету
     - Время: ~300–800 мс → страница секунду без стилей (FOUC)
     - В медленной сети: 2–3 секунды мерцание
-->
```

При этом у проекта **уже установлены** Tailwind зависимости (`package.json` существует).

---

### Средний баг #4 — нечитаемый код в renderVoiceGrid

**Файл:** `static/js/app.js`, строка 177 (одна строка — 310+ символов)

```js
// КАК ЕСТЬ — невозможно читать на экране:
container.innerHTML = list.map((v) => `<div class="voice-card ${selectedId === v.id ? "selected" : ""}" data-voice="${v.id}"><div class="voice-avatar">${v.emoji}</div><div class="voice-name">${v.name}</div><button class="voice-preview-btn" type="button" data-preview="${v.id}"><i class="fas fa-play"></i></button></div>`).join("");
```

Кроме читаемости — **это дыра XSS**: если `v.name` или `v.emoji` придут со сломанными
данными с сервера, в innerHTML попадёт произвольный HTML. Преподаватель по безопасности
это заметит.

---

### Средний баг #5 — голосовая сетка мигает при загрузке

**Файл:** `static/js/app.js`, строки 95–118 (метод `loadVoices`)

```
Страница открыта → voiceGrid ПУСТОЙ → 200–400 мс → голоса появились
```

Пользователь видит пустой блок «Выбор голоса», затем внезапно появляются карточки.
Нет loading-состояния (скелетон или спиннер).

---

### Средний баг #6 — аккордеон «Расширенные настройки» не сохраняет состояние

**Файл:** `templates/premium_index.html`, строки 192–311

При каждой перезагрузке страницы аккордеон закрыт. Если пользователь всегда
работает с расширенными настройками — каждый раз открывает вручную.

---

### Малый баг #7 — версионирование CSS непоследовательное

```html
<!-- highlight-player.css — хардкод версии -->
<link rel="stylesheet" href="/static/css/highlight-player.css?v=20260219-polish1">

<!-- premium-main.css — автоматический MD5-хеш (правильно) -->
<link rel="stylesheet" href="/static/css/premium-main.css?v={{ css_v }}">
```

`routes_static.py` вычисляет MD5-хеш только для `premium-main.css`. Изменения в
`highlight-player.css` не инвалидируют кеш браузера автоматически.

---

## ИТОГ ДИАГНОСТИКИ

| # | Баг | Серьёзность | Файл | Строка | Время исправления |
|---|-----|-------------|------|--------|------------------|
| 1 | `window.app` не задан — кнопки удаления сломаны | **Критический** | `app.js` | 223 | 2 мин |
| 2 | EN-режим: нет UX-подсказки почему один голос | **Высокий** | `premium_index.html` | 178–181 | 30 мин |
| 3 | Tailwind CDN — мерцание 300–800 мс | **Высокий** | `premium_index.html` | 13 | 2 часа |
| 4 | Нечитаемый код + XSS в renderVoiceGrid | **Средний** | `app.js` | 177 | 1 час |
| 5 | Нет loading-состояния в голосовой сетке | **Средний** | `app.js` | 95–118 | 45 мин |
| 6 | Аккордеон не сохраняет состояние | **Малый** | `app.js` | любой init | 20 мин |
| 7 | Версионирование highlight-player.css — хардкод | **Малый** | `routes_static.py` | 28 | 10 мин |

---

---

# СПРИНТ 1 — «Надёжность: починить всё что сломано»
**Дни 1–7**

### Цель спринта
После спринта 1: все элементы UI работают как ожидается, ни одна кнопка не вызывает исключений в консоли.

---

## Задача 1.1 — Исправить `window.app` (30 мин)

**Файл:** `static/js/app.js`, строка 223

```js
// БЫЛО:
new PremiumApp();

// СТАЛО:
window.app = new PremiumApp();
```

**Проверка:**
1. Открыть браузер, DevTools → Console
2. Нажать «Удалить старше 7 дней»
3. Должен появиться запрос к API, а не `ReferenceError`

---

## Задача 1.2 — UX для EN-режима: объяснить почему один голос (1 час)

**Проблема:** пользователь видит 1 карточку в EN и думает что сломано.

**Файл:** `templates/premium_index.html`, строки 178–181

```html
<!-- БЫЛО: -->
<div class="section-subtitle mb-2 text-sm text-sky-300">Голос для английского</div>
<div class="voice-grid !grid-cols-1 sm:!grid-cols-2 lg:!grid-cols-3" id="voiceGridEn">
    <!-- EN voices -->
</div>

<!-- СТАЛО: -->
<div class="section-subtitle mb-2 text-sm text-sky-300">Голос для английского</div>
<div class="mb-2 rounded-lg border border-sky-400/20 bg-sky-500/8 px-3 py-2 text-xs text-sky-300/80">
    ℹ️ Yandex SpeechKit предоставляет один EN-голос (<strong>John</strong>).
    Для женского EN-голоса включите смешанный режим и выберите голос «Алиса» —
    у неё нейтральный акцент для английских слов.
</div>
<div class="voice-grid !grid-cols-1 sm:!grid-cols-2 lg:!grid-cols-3" id="voiceGridEn">
    <!-- EN voices -->
</div>
```

**Файл:** `templates/premium_index.html`, строки 154–162 (singleVoiceSection)

```html
<!-- Добавить подпись под заголовком когда выбран EN: -->
<div id="enVoiceNotice" class="hidden mb-3 rounded-lg border border-amber-400/30
     bg-amber-500/10 px-3 py-2 text-xs text-amber-300">
    🇺🇸 Английский режим. Голос: <strong>John</strong> (Yandex SpeechKit EN).
    Для смешанного текста RU+EN используйте «Смешанный режим» выше.
</div>
```

**Файл:** `static/js/app.js`, метод `setLanguage` (строка 164 — после `this.renderVoices()`)

```js
setLanguage(language) {
    // ... существующий код ...
    this.renderVoices();

    // ДОБАВИТЬ:
    const enNotice = document.getElementById("enVoiceNotice");
    if (enNotice) enNotice.classList.toggle("hidden", language !== "en-US");
}
```

---

## Задача 1.3 — Loading-скелетон в голосовой сетке (45 мин)

**Файл:** `static/js/app.js`, строки 159–162 (в `renderVoices`, вызов рендера)

```js
// БЫЛО: голосовой грид просто пустой пока грузится

// СТАЛО — показать заглушки до загрузки:
renderVoiceGrid(container, list = [], onSelect, selectedId) {
    if (!container) return;
    // Если список пустой и ещё не загружали — показать скелетон
    if (list.length === 0) {
        container.innerHTML = `
            <div class="voice-card skeleton animate-pulse">
                <div class="voice-avatar bg-slate-700 rounded-full w-10 h-10"></div>
                <div class="voice-name bg-slate-700 rounded w-16 h-3 mt-2"></div>
            </div>`.repeat(3);
        return;
    }
    // ... остальной код ...
}
```

**Файл:** `static/css/premium-main.css` — добавить стиль скелетона:

```css
/* === Voice skeleton loader === */
.voice-card.skeleton {
    pointer-events: none;
    opacity: 0.5;
}
@keyframes pulse {
    0%, 100% { opacity: 0.5; }
    50%       { opacity: 1.0; }
}
.animate-pulse { animation: pulse 1.5s ease-in-out infinite; }
```

---

## Задача 1.4 — Исправить XSS и читаемость renderVoiceGrid (1 час)

**Файл:** `static/js/app.js`, строка 177

Текущий код уязвим: `v.name` вставляется через `innerHTML` без экранирования.
Если сервер вернёт `name: "<script>alert(1)</script>"` — выполнится XSS.

```js
// БЫЛО — одна строка 310+ символов с innerHTML:
container.innerHTML = list.map((v) => `<div class="voice-card ...>${v.name}...`).join("");

// СТАЛО — используем createElement и textContent (безопасно + читаемо):
renderVoiceGrid(container, list = [], onSelect, selectedId) {
    if (!container) return;
    if (list.length === 0) {
        // скелетон из задачи 1.3
        return;
    }

    container.innerHTML = "";   // очищаем контейнер

    for (const v of list) {
        const card = document.createElement("div");
        card.className = `voice-card${selectedId === v.id ? " selected" : ""}`;
        card.dataset.voice = v.id;

        const avatar = document.createElement("div");
        avatar.className = "voice-avatar";
        avatar.textContent = v.emoji;   // textContent — безопасно

        const name = document.createElement("div");
        name.className = "voice-name";
        name.textContent = v.name;      // textContent — безопасно, не XSS

        const previewBtn = document.createElement("button");
        previewBtn.className = "voice-preview-btn";
        previewBtn.type = "button";
        previewBtn.dataset.preview = v.id;
        previewBtn.innerHTML = '<i class="fas fa-play"></i>';

        card.append(avatar, name, previewBtn);
        container.appendChild(card);

        card.addEventListener("click", () => onSelect(v.id));
        previewBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            this.playVoicePreview(v.id, this.resolvePreviewLanguage(container));
        });
    }
}
```

---

## Задача 1.5 — Сохранение состояния аккордеона в localStorage (20 мин)

**Файл:** `templates/premium_index.html`, строки 476–481 — заменить функцию:

```js
function toggleAdvancedSettings() {
    const content = document.getElementById("advancedContent");
    const icon = document.getElementById("advancedIcon");
    const isNowOpen = content.classList.toggle("open");
    icon.classList.toggle("open", isNowOpen);
    localStorage.setItem("advancedOpen", isNowOpen ? "1" : "0");
}

// Восстановить при загрузке страницы:
(function restoreAccordion() {
    if (localStorage.getItem("advancedOpen") === "1") {
        document.getElementById("advancedContent")?.classList.add("open");
        document.getElementById("advancedIcon")?.classList.add("open");
    }
})();
```

---

## Задача 1.6 — Автоматическое версионирование highlight-player.css (10 мин)

**Файл:** `app/routes_static.py`, строка 28–29

```python
# БЫЛО:
css_v = css_version(str(service.config.base_dir / "static/css/premium-main.css"))

# СТАЛО — считаем хеш от обоих CSS-файлов:
css_v = css_version(str(service.config.base_dir / "static/css/premium-main.css"))
css_v2 = css_version(str(service.config.base_dir / "static/css/highlight-player.css"))
rendered = (f.read()
    .replace("{{ css_v }}", css_v)
    .replace("{{ css_v2 }}", css_v2))
```

**Файл:** `templates/premium_index.html`, строка 26

```html
<!-- БЫЛО: хардкод -->
<link rel="stylesheet" href="/static/css/highlight-player.css?v=20260219-polish1">

<!-- СТАЛО: автохеш -->
<link rel="stylesheet" href="/static/css/highlight-player.css?v={{ css_v2 }}">
```

---

## Итог Спринта 1

После выполнения всех задач:

| Было | Стало |
|------|-------|
| Кнопки «Удалить» бросают `ReferenceError` | Работают корректно |
| EN-режим: 1 карточка без объяснений | EN-режим: 1 карточка + информационная подсказка |
| Голосовая сетка мигает (0 → карточки) | Показывается скелетон-анимация |
| 310-символьная строка с XSS-уязвимостью | Читаемый код с `textContent` |
| Аккордеон всегда закрыт при перезагрузке | Запоминает состояние |
| `highlight-player.css` со старой версией в кеше | Автоматическая инвалидация кеша |

**Трудозатраты:** ~4 часа

---

---

# СПРИНТ 2 — «Качество: превратить «работает» в «приятно пользоваться»»
**Дни 8–14**

### Цель спринта
После спринта 2: приложение ощущается как профессиональный инструмент — состояние сохраняется, пользователь всегда знает что происходит, CSS загружается без мерцания.

---

## Задача 2.1 — Убрать Tailwind CDN, перейти на собственную сборку (2 часа)

**Проблема:** CDN Play Mode скачивает 357 KB JS и генерирует CSS на лету в браузере.

**Почему это важно для курсовой:** преподаватель откроет DevTools → Network →
увидит `tailwindcss.com` CDN. Это сразу минус: «студент не умеет настраивать сборку».

**Шаг 1.** `package.json` уже есть в проекте. Добавить скрипт:

```json
{
  "scripts": {
    "css:build": "npx tailwindcss -i ./static/css/input.css -o ./static/css/tailwind.min.css --minify",
    "css:watch": "npx tailwindcss -i ./static/css/input.css -o ./static/css/tailwind.min.css --watch"
  }
}
```

**Шаг 2.** Создать `static/css/input.css`:

```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

**Шаг 3.** Создать `tailwind.config.js` в корне (уже есть конфиг в HTML — перенести):

```js
/** @type {import('tailwindcss').Config} */
module.exports = {
    content: ["./templates/**/*.html", "./static/js/**/*.js"],
    darkMode: ["class", '[data-theme="dark"]'],
    theme: {
        extend: {
            boxShadow: {
                premium: "0 20px 60px rgba(15, 23, 42, 0.45)",
            },
        },
    },
};
```

**Шаг 4.** Запустить сборку:
```bash
npm run css:build
# Создаст static/css/tailwind.min.css (~15 KB вместо 357 KB CDN)
```

**Шаг 5.** В `templates/premium_index.html` заменить:

```html
<!-- УБРАТЬ: -->
<script src="https://cdn.tailwindcss.com"></script>
<script>tailwind.config = { ... };</script>

<!-- ДОБАВИТЬ (перед premium-main.css): -->
<link rel="stylesheet" href="/static/css/tailwind.min.css?v={{ css_tw }}">
```

**Шаг 6.** В `routes_static.py` добавить версионирование для tailwind.min.css:

```python
css_tw = css_version(str(service.config.base_dir / "static/css/tailwind.min.css"))
```

**Результат:** страница загружается без мерцания (~300 мс быстрее на медленном соединении).

---

## Задача 2.2 — localStorage для выбора голоса (45 мин)

**Зачем:** сейчас при перезагрузке страницы пользователь всегда видит «Джейн».
Если он предпочитает «Филипп» — каждый раз выбирает вручную.

**Файл:** `static/js/app.js` — обновить `constructor` и методы `selectVoice*`:

```js
constructor() {
    // Восстановить сохранённые голоса:
    const saved = {
        voiceRu: localStorage.getItem("pref_voice_ru") || "jane",
        voiceEn: localStorage.getItem("pref_voice_en") || "john",
        language: localStorage.getItem("pref_language") || "ru-RU",
    };

    this.state = {
        currentLanguage: saved.language,
        selectedVoice: null,
        selectedVoiceRu: saved.voiceRu,
        selectedVoiceEn: saved.voiceEn,
        // ... остальное без изменений
    };
    // ...
}

// Обновить методы выбора голоса:
selectVoiceRu(id) {
    this.state.selectedVoiceRu = id;
    localStorage.setItem("pref_voice_ru", id);   // сохраняем
    this.renderVoices();
}

selectVoiceEn(id) {
    this.state.selectedVoiceEn = id;
    localStorage.setItem("pref_voice_en", id);   // сохраняем
    this.renderVoices();
}

setLanguage(language) {
    // ... существующий код ...
    localStorage.setItem("pref_language", language);   // сохраняем язык
}
```

---

## Задача 2.3 — Счётчик символов с цветовой индикацией (30 мин)

**Файл:** `templates/premium_index.html` — уже есть `id="charCount"` и `id="lengthBar"`.
Но JS-обработчик для них не найден в `app.js`. Нужно подключить.

**Файл:** `static/js/app.js`, в `bindEvents()`:

```js
// ДОБАВИТЬ в bindEvents():
this.elements.text?.addEventListener("input", () => this.updateCharCounter());
```

**Добавить метод:**

```js
updateCharCounter() {
    const text = this.elements.text?.value || "";
    const len = text.length;
    const max = 50000;
    const pct = Math.min((len / max) * 100, 100);

    const charCount = document.getElementById("charCount");
    const lengthBar = document.getElementById("lengthBar");

    if (charCount) charCount.textContent = len.toLocaleString("ru-RU");

    if (lengthBar) {
        lengthBar.style.width = `${pct}%`;
        // Цвет по заполненности:
        lengthBar.className = "length-bar " + (
            pct < 60 ? "bg-green-500" :
            pct < 85 ? "bg-amber-400" :
                       "bg-red-500"
        );
    }
}
```

---

## Задача 2.4 — Улучшить сообщения об ошибках (30 мин)

**Текущая ситуация:** при ошибке API показывается техническое сообщение:
`❌ 400 Bad Request: voice 'lea' not found`

**Файл:** `static/js/modules/synthesis.js`, в блоке `catch (error)`:

```js
// БЫЛО:
this.notify?.show(`❌ ${error.message}`, "error");

// СТАЛО — добавить humanReadableError():
catch (error) {
    if (error.name === "AbortError") {
        this.notify?.show("Синтез отменён", "warning");
    } else {
        this.notify?.show(`❌ ${this.humanReadableError(error.message)}`, "error");
    }
}

humanReadableError(message) {
    if (message.includes("401") || message.includes("OAuth"))
        return "Ошибка авторизации Yandex: токен истёк. Перезапустите сервер.";
    if (message.includes("429"))
        return "Слишком много запросов. Подождите 10 секунд и попробуйте снова.";
    if (message.includes("voice") && message.includes("not found"))
        return "Выбранный голос не поддерживается. Попробуйте другой голос.";
    if (message.includes("Failed to fetch") || message.includes("NetworkError"))
        return "Нет соединения с сервером. Проверьте что сервер запущен.";
    if (message.includes("500"))
        return "Внутренняя ошибка сервера. Проверьте логи приложения.";
    return message;
}
```

---

## Задача 2.5 — Добавить визуальный индикатор языка рядом с голосом (45 мин)

**Зачем:** пользователь не всегда понимает что нажал EN и теперь синтез идёт на английском.
Нужна постоянная индикация текущего языка.

**Файл:** `templates/premium_index.html`, строки 154–162

```html
<!-- Добавить в singleVoiceSection рядом с section-title: -->
<div class="section-title">
    <i class="fas fa-microphone-alt"></i>
    Выбор голоса
    <!-- Бейджик активного языка: -->
    <span id="activeLangBadge"
          class="ml-auto text-xs font-normal px-2 py-0.5 rounded-full bg-slate-700 text-slate-300">
        🇷🇺 Русский
    </span>
</div>
```

**Файл:** `static/js/app.js`, добавить в `setLanguage()`:

```js
const badge = document.getElementById("activeLangBadge");
if (badge) {
    badge.textContent = language === "ru-RU" ? "🇷🇺 Русский" : "🇺🇸 English";
}
```

---

## Итог Спринта 2

| Было | Стало |
|------|-------|
| Tailwind CDN, 357 KB, мерцание 300–800 мс | Собранный CSS 15 KB, мерцание отсутствует |
| Голос сбрасывается на «Джейн» при перезагрузке | Предпочтения сохраняются в localStorage |
| Счётчик символов не обновляется | Обновляется с цветовой индикацией |
| Технические ошибки API в UI (`400 Bad Request`) | Понятные сообщения на русском |
| Не ясно какой язык активен при выборе голоса | Бейджик «🇷🇺 Русский» / «🇺🇸 English» |

**Трудозатраты:** ~6 часов

---

---

# ИТОГОВАЯ ТАБЛИЦА СПРИНТОВ

| Задача | Спринт | Сложность | Видимость для пользователя | Оценка риска |
|--------|--------|-----------|---------------------------|--------------|
| 1.1 `window.app` fix | 1 | Минимальная (1 строка) | Критическая — кнопки заработают | Нулевой |
| 1.2 EN-режим UX | 1 | Низкая | Высокая — снимает вопросы | Нулевой |
| 1.3 Скелетон голосов | 1 | Низкая | Средняя — полировка | Нулевой |
| 1.4 XSS + читаемость | 1 | Средняя | Низкая (но важно для безопасности) | Нулевой |
| 1.5 Аккордеон localStorage | 1 | Минимальная | Средняя — удобство | Нулевой |
| 1.6 CSS версионирование | 1 | Минимальная | Низкая — технический | Нулевой |
| 2.1 Tailwind сборка | 2 | Высокая (настройка) | Высокая — скорость загрузки | Средний* |
| 2.2 localStorage голосов | 2 | Средняя | Высокая — удобство | Низкий |
| 2.3 Счётчик символов | 2 | Низкая | Средняя | Нулевой |
| 2.4 Человечные ошибки | 2 | Низкая | Высокая — UX при сбоях | Нулевой |
| 2.5 Бейджик языка | 2 | Низкая | Средняя | Нулевой |

*Задача 2.1 требует запустить `npm run css:build` после каждого изменения HTML/CSS —
не забыть добавить эту команду в `start_premium.sh`.

---

# ПРОВЕРКА РЕЗУЛЬТАТА

После обоих спринтов открыть браузер и пройти чеклист:

```
СПРИНТ 1:
☐ Консоль DevTools чистая (0 ошибок при загрузке)
☐ Нажать "Удалить старше 7 дней" → запрос ушёл, нет ReferenceError
☐ Нажать "🇺🇸 English" → появляется плашка с объяснением одного голоса
☐ Обновить страницу → голосовые карточки показывают скелетон, затем голоса
☐ Открыть "Расширенные настройки", обновить страницу → остаются открытыми

СПРИНТ 2:
☐ DevTools → Network → нет запроса к cdn.tailwindcss.com
☐ Выбрать "Филипп", обновить страницу → "Филипп" выбран по-прежнему
☐ Ввести 40 000 символов → счётчик показывает красный цвет
☐ Отключить сервер → нажать "Синтезировать" → человечное сообщение об ошибке
☐ Нажать "🇺🇸 English" → бейджик показывает "🇺🇸 English"
```

---

*Документ составлен на основе анализа исходного кода проекта: `app.js`, `synthesis.js`, `premium_index.html`, `voice_manager.py`, `routes_static.py`.*

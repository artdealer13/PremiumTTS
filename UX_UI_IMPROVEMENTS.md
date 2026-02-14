# План UX/UI улучшений PremiumTTS

> Приоритетные улучшения пользовательского опыта для защиты курсовой

## 🎯 Цель

Сделать интерфейс **проще**, **понятнее**, **интуитивнее** — чтобы новый пользователь мог начать работу без инструкций.

---

## 🔴 Текущие проблемы UX

### 1. Перегруженность первого экрана

```
❌ Сейчас пользователя встречают:
├─ Text area (большая)
├─ Language selector (3 варианта)
├─ Voice selector (8+ голосов)
├─ Voice Russian selector (mixed mode)
├─ Voice English selector (mixed mode)
├─ Format selector (3 варианта)
├─ Sample Rate selector (3 варианта)
├─ Speed slider (новый)
├─ Emotion selector (новый)
├─ Output Type radio (2 варианта)
└─ 3 большие кнопки

= 11+ элементов управления для ПЕРВОГО синтеза!
```

**Проблема:** Cognitive overload — пользователь не знает с чего начать.

### 2. Нет guidance

```
❌ Что не понятно:
├─ Какие настройки обязательны?
├─ Какие настройки можно пропустить?
├─ Что такое "mixed mode"?
├─ Зачем нужна эмоция?
├─ Какая скорость оптимальна?
└─ Сколько времени займёт синтез?
```

**Проблема:** Пользователь боится сделать что-то неправильно.

### 3. Feedback отсутствует

```
❌ Во время синтеза:
├─ Только спиннер
├─ Нет процента готовности
├─ Нет времени оставшегося
└─ Нельзя отменить

❌ После синтеза:
├─ Файл появляется в истории без анимации
├─ Нет звукового сигнала готовности
└─ Не понятно что произошло
```

**Проблема:** Пользователь не понимает что происходит.

### 4. Мобильная версия не оптимизирована

```
❌ На телефоне:
├─ Кнопки слишком маленькие (< 44px)
├─ Selectы неудобны (нужны native пикеры)
├─ Горизонтальный скролл на малых экранах
└─ Нет touch gestures (swipe для истории)
```

**Проблема:** Неудобно использовать на мобильных устройствах.

---

## ✅ План улучшений (по приоритету)

### 🥇 Уровень 1: Quick Wins (1-2 часа)

#### 1.1 Упрощение первого экрана
```diff
Скрыть Advanced настройки под аккордеон:

+ [▼ Advanced Settings] (collapsed by default)
     ├─ Format: MP3
     ├─ Sample Rate: 48000
     ├─ Speed: 1.0x
     └─ Emotion: neutral

По умолчанию видимы только:
+ Text area (обязательно)
+ Voice selector (топ-3 голоса)
+ Language (auto-detect из текста!)
+ [Synthesize] кнопка

Остальное — опционально, для опытных пользователей.
```

**Код:**
```html
<style>
.advanced-settings {
    display: none; /* По умолчанию скрыт */
}
.advanced-settings.open {
    display: block;
}
</style>

<button id="toggleAdvanced">⚙️ Advanced Settings</button>
<div class="advanced-settings">
    <!-- Format, Sample Rate, Speed, Emotion -->
</div>

<script>
document.getElementById('toggleAdvanced').onclick = () => {
    document.querySelector('.advanced-settings').classList.toggle('open');
};
</script>
```

**Эффект:** -7 видимых элементов → меньше confusion.

---

#### 1.2 Дефолтные значения с умом

```javascript
// Автоопределение языка из текста
const text = document.getElementById('text').value;
const language = detectLanguage(text); // ru-RU или en-US
document.getElementById('language').value = language;

// Автовыбор голоса для языка
const defaultVoices = {
    'ru-RU': 'alena',  // Женский, приятный
    'en-US': 'john'    // Мужской, чёткий
};
document.getElementById('voice').value = defaultVoices[language];

// Дефолтные настройки "для большинства"
document.getElementById('format').value = 'mp3';
document.getElementById('sampleRate').value = '48000';
document.getElementById('speed').value = '1.0';
document.getElementById('emotion').value = 'neutral';
```

**Эффект:** Пользователь может просто ввести текст и нажать Synthesize.

---

#### 1.3 Улучшенный прогресс-бар

```html
<div id="progressContainer" style="display: none;">
    <div class="progress-bar">
        <div id="progressFill" style="width: 0%;"></div>
    </div>
    <div class="progress-text">
        <span id="progressPercent">0%</span>
        <span id="progressStatus">Preparing...</span>
    </div>
</div>

<script>
// Симуляция прогресса (пока нет real-time streaming)
function simulateProgress() {
    let progress = 0;
    const interval = setInterval(() => {
        progress += Math.random() * 15;
        if (progress > 90) progress = 90; // Зависаем на 90% до ответа
        
        document.getElementById('progressFill').style.width = progress + '%';
        document.getElementById('progressPercent').textContent = Math.floor(progress) + '%';
        
        // Меняем статус
        if (progress < 30) {
            document.getElementById('progressStatus').textContent = 'Preparing text...';
        } else if (progress < 60) {
            document.getElementById('progressStatus').textContent = 'Synthesizing audio...';
        } else {
            document.getElementById('progressStatus').textContent = 'Almost done...';
        }
    }, 500);
    
    return interval; // Остановить когда получим ответ
}
</script>
```

**Эффект:** Пользователь видит что что-то происходит, не волнуется.

---

### 🥈 Уровень 2: Important (3-4 часа)

#### 2.1 Tooltips для непонятных настроек

```html
<label for="emotion">
    Emotion 
    <span class="tooltip" data-tip="Emotional coloring of the voice: neutral for news, good for stories, evil for warnings">
        ℹ️
    </span>
</label>

<style>
.tooltip {
    position: relative;
    cursor: help;
}
.tooltip:hover::after {
    content: attr(data-tip);
    position: absolute;
    background: #333;
    color: white;
    padding: 8px;
    border-radius: 4px;
    font-size: 12px;
    width: 200px;
    z-index: 1000;
    top: 120%;
    left: 50%;
    transform: translateX(-50%);
}
</style>
```

**Эффект:** Пользователь понимает зачем каждая настройка.

---

#### 2.2 Presets (быстрые шаблоны)

```html
<div class="presets">
    <button class="preset" data-preset="audiobook">
        📖 Audiobook
    </button>
    <button class="preset" data-preset="learning">
        🎓 Learning
    </button>
    <button class="preset" data-preset="fast">
        ⚡ Fast Reading
    </button>
</div>

<script>
const presets = {
    audiobook: {
        speed: '1.3',
        emotion: 'neutral',
        voice: 'filipp',
        format: 'mp3',
        sampleRate: '48000'
    },
    learning: {
        speed: '0.8',
        emotion: 'good',
        voice: 'alena',
        format: 'mp3',
        sampleRate: '48000'
    },
    fast: {
        speed: '1.8',
        emotion: 'neutral',
        voice: 'filipp',
        format: 'oggopus',
        sampleRate: '16000'
    }
};

document.querySelectorAll('.preset').forEach(btn => {
    btn.onclick = () => {
        const preset = presets[btn.dataset.preset];
        Object.keys(preset).forEach(key => {
            document.getElementById(key).value = preset[key];
        });
        // Visual feedback
        btn.classList.add('active');
        setTimeout(() => btn.classList.remove('active'), 500);
    };
});
</script>
```

**Эффект:** Новый пользователь выбирает "Audiobook" и получает оптимальные настройки.

---

#### 2.3 Мобильная оптимизация

```css
/* Touch-friendly buttons */
@media (max-width: 768px) {
    button, select, input[type="range"] {
        min-height: 44px; /* Apple HIG рекомендует 44x44px */
        font-size: 16px;   /* Prevents zoom on iOS */
    }
    
    /* Большой текстареа для ввода */
    textarea {
        min-height: 200px;
        font-size: 16px;
    }
    
    /* История файлов — вертикальные карточки */
    .file-item {
        width: 100%;
        margin-bottom: 12px;
    }
    
    /* Скрыть лишнее на малых экранах */
    .description {
        display: none;
    }
}

/* Swipe gesture для истории */
.file-item {
    touch-action: pan-y;
}
```

**JavaScript для swipe:**
```javascript
let touchStartX = 0;
document.querySelectorAll('.file-item').forEach(item => {
    item.addEventListener('touchstart', (e) => {
        touchStartX = e.touches[0].clientX;
    });
    
    item.addEventListener('touchend', (e) => {
        const touchEndX = e.changedTouches[0].clientX;
        const diff = touchStartX - touchEndX;
        
        if (diff > 50) {
            // Swipe left → delete
            if (confirm('Delete this file?')) {
                item.remove();
            }
        }
    });
});
```

**Эффект:** Удобно использовать на телефоне.

---

### 🥉 Уровень 3: Nice-to-have (5-6 часов)

#### 3.1 Onboarding для новых пользователей

```javascript
// Показывать только при первом визите
if (!localStorage.getItem('visited')) {
    showOnboarding();
    localStorage.setItem('visited', 'true');
}

function showOnboarding() {
    const steps = [
        {
            element: '#text',
            message: '1. Enter text here (Russian or English)'
        },
        {
            element: '#voice',
            message: '2. Choose a voice (alena is recommended)'
        },
        {
            element: '#synthesizeBtn',
            message: '3. Click Synthesize and wait ~10 seconds'
        },
        {
            element: '#filesSection',
            message: '4. Your audio will appear here. Click to play!'
        }
    ];
    
    // Highlight каждого элемента по очереди
    steps.forEach((step, index) => {
        setTimeout(() => {
            highlightElement(step.element, step.message);
        }, index * 2000);
    });
}
```

**Эффект:** Новый пользователь понимает как пользоваться за 10 секунд.

---

#### 3.2 Voice preview (послушать голоса)

```html
<select id="voice">
    <option value="alena">Alena (Russian, Female) 🔊</option>
    <option value="filipp">Filipp (Russian, Male) 🔊</option>
</select>

<button id="previewVoice" class="preview-btn">
    🔊 Preview Voice
</button>

<script>
document.getElementById('previewVoice').onclick = async () => {
    const voice = document.getElementById('voice').value;
    const sampleText = {
        'alena': 'Привет! Я голос Алёна.',
        'filipp': 'Привет! Я голос Филипп.',
        'john': 'Hello! I am John voice.',
        'lea': 'Hello! I am Lea voice.'
    };
    
    // Синтезируем короткую фразу
    const formData = new FormData();
    formData.append('text', sampleText[voice]);
    formData.append('voice', voice);
    formData.append('language', voice.includes('john') || voice.includes('lea') ? 'en-US' : 'ru-RU');
    formData.append('format', 'mp3');
    formData.append('sampleRate', '16000'); // Быстрее
    
    const response = await fetch('/synthesize_premium', { method: 'POST', body: formData });
    const blob = await response.blob();
    const audio = new Audio(URL.createObjectURL(blob));
    audio.play();
};
</script>
```

**Эффект:** Пользователь может послушать как звучит каждый голос перед выбором.

---

#### 3.3 Keyboard shortcuts reminder

```html
<div class="shortcuts-hint" style="position: fixed; bottom: 20px; right: 20px; opacity: 0.6;">
    <small>
        💡 Tip: Press Ctrl+Enter to synthesize
    </small>
</div>
```

**Эффект:** Опытные пользователи узнают про горячие клавиши.

---

## 📊 Измеримые улучшения

### До улучшений (текущее состояние)

| Метрика | Значение |
|---------|----------|
| **Time to First Synthesis** | 2-3 минуты (confusion) |
| **Видимых настроек** | 11+ элементов |
| **Cognitive Load** | Высокий |
| **Mobile Usability** | 3/10 |
| **Onboarding** | Отсутствует |

### После улучшений (целевое состояние)

| Метрика | Значение |
|---------|----------|
| **Time to First Synthesis** | 30 секунд |
| **Видимых настроек** | 4 элемента (остальные скрыты) |
| **Cognitive Load** | Низкий |
| **Mobile Usability** | 8/10 |
| **Onboarding** | 4-step tour |

---

## 🎨 Визуальные улучшения (quick wins)

### Цветовая схема

```css
/* Текущая — всё темно-серое, скучно */
/* Новая — акценты на важном */

:root {
    --primary: #3b82f6;     /* Синий — кнопка Synthesize */
    --success: #10b981;     /* Зелёный — готово */
    --warning: #f59e0b;     /* Оранжевый — в процессе */
    --danger: #ef4444;      /* Красный — ошибка */
    --neutral: #6b7280;     /* Серый — второстепенное */
}

/* Главная кнопка — яркая */
#synthesizeBtn {
    background: var(--primary);
    color: white;
    font-size: 18px;
    padding: 16px 32px;
    border-radius: 12px;
    box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
    transition: all 0.2s;
}

#synthesizeBtn:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 16px rgba(59, 130, 246, 0.4);
}

/* Кнопка в процессе */
#synthesizeBtn.loading {
    background: var(--warning);
    cursor: not-allowed;
}

/* Success feedback */
.file-item.new {
    animation: slideIn 0.3s ease-out;
    border-left: 4px solid var(--success);
}

@keyframes slideIn {
    from {
        opacity: 0;
        transform: translateY(-20px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}
```

---

## 🧪 A/B тестирование (если есть время)

```javascript
// Тестируем два варианта UI
const variant = Math.random() > 0.5 ? 'A' : 'B';

if (variant === 'A') {
    // Текущий UI
    document.body.classList.add('variant-a');
} else {
    // Упрощённый UI
    document.body.classList.add('variant-b');
    hideAdvancedSettings();
    showPresets();
}

// Собираем метрики
analytics.track('variant_shown', { variant });

// При синтезе
document.getElementById('synthesizeBtn').onclick = () => {
    analytics.track('synthesis_started', { 
        variant,
        time_to_first_synthesis: Date.now() - sessionStart
    });
};
```

---

## ✅ Чеклист для курсовой

**Минимум для защиты (2 часа работы):**
- [ ] Скрыть Advanced Settings под аккордеон
- [ ] Дефолтные значения для всех настроек
- [ ] Прогресс-бар с процентами (хотя бы симуляция)
- [ ] Tooltips для непонятных полей
- [ ] Мобильная оптимизация (min-height: 44px для кнопок)

**Хорошо бы добавить (ещё 2 часа):**
- [ ] Presets (Audiobook, Learning, Fast)
- [ ] Voice preview
- [ ] Onboarding для новых пользователей
- [ ] Улучшенная цветовая схема

**Если осталось время (ещё 2 часа):**
- [ ] Анимации (slide in для новых файлов)
- [ ] Swipe gestures на мобильных
- [ ] Keyboard shortcuts reminder
- [ ] Error recovery UI

---

## 💡 Главное правило UX

> **Don't make me think!** (Steve Krug)

Пользователь должен **интуитивно понимать** что делать, без чтения инструкций.

**Тест:**
Дать приложение незнакомому человеку и засечь время до первого успешного синтеза.
- **> 2 минуты** — UI плохой
- **1-2 минуты** — нормально
- **< 1 минуты** — отлично

**Цель:** < 1 минуты.

---

**Дата:** 13 февраля 2026  
**Статус:** План UX/UI улучшений готов  
**Приоритет:** Уровень 1 (Quick Wins) — сделать ДО курсовой

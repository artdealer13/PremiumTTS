# PremiumTTS — Quality Roadmap

**Принцип:** максимум эффекта на ощущение качества, минимум риска для текущей архитектуры.
Каждый пункт — самостоятельная итерация с конкретным файлом и метрикой успеха.

---

## 1. Quality Modes — «1 кнопка вместо 6 параметров»

**Что сейчас:** 4 пресета в `premium-app.js:402` — есть, но спрятаны в меню.

**Что добавить:** вынести как главный UI-выбор на первый экран, показать ожидание звучания.

```js
// Расширить пресеты в premium-app.js
this.qualityPresets = {
    podcast:   { speed:'1.05', emotion:'good',    style:'friendly', useSsml:true,  voice:'alexander', label:'🎙 Подкаст',     hint:'Живо и энергично'  },
    audiobook: { speed:'0.90', emotion:'neutral', style:'neutral',  useSsml:true,  voice:'alena',     label:'📖 Аудиокнига', hint:'Плавно и с расстановкой' },
    lecture:   { speed:'0.95', emotion:'neutral', style:'strict',   useSsml:true,  voice:'filipp',    label:'🎓 Лекция',     hint:'Чётко и по делу'  },
    narration: { speed:'0.88', emotion:'good',    style:'cheerful', useSsml:true,  voice:'dasha',     label:'🎭 Нарратив',   hint:'Тепло и выразительно' },
    whisper:   { speed:'0.85', emotion:'neutral', style:'whisper',  useSsml:true,  voice:'marina',    label:'🤫 Шёпот',      hint:'Тихо и интимно' },
};
```

**Метрика успеха:** пользователь кликает пресет → получает хороший звук без ручной настройки.

**Файлы:** `static/js/premium-app.js`, `templates/premium_index.html`
**Риск:** нулевой (только UI, данные к API те же)

---

## 2. SSML-паузы по умолчанию (авто-включение)

**Что сейчас:** `use_ssml` параметр пронизан до клиента, но `_build_ssml()` не реализован.

**Что добавить:** статический метод в `yandex_client.py`:

```python
@staticmethod
def _build_ssml(text: str) -> str:
    import html, re
    safe = html.escape(text)
    safe = re.sub(r'([.!?])\s+', r'\1 <break time="450ms"/> ', safe)  # между предложениями
    safe = re.sub(r'([,;:])\s+', r'\1 <break time="150ms"/> ', safe)  # после запятых
    safe = re.sub(r'\n{2,}', ' <break time="700ms"/> ', safe)          # абзацы
    return f'<speak>{safe}</speak>'
```

И в `synthesize()` при `use_ssml=True`:
```python
if use_ssml:
    data["ssml"] = self._build_ssml(text)  # ← было data["ssml"] = text (raw)
```

**Почему важно:** без пауз слова склеиваются — особенно заметно при длинных текстах.
Сейчас `use_ssml=True` слал сырой текст, что неверно — нужна обёртка `<speak>`.

**Файлы:** `app/yandex_client.py` (+1 метод, -1 строка), `tests/test_yandex_client.py`
**Риск:** низкий (один метод, явно тестируемый)

---

## 3. Loudness Normalization — «ровный дорогой звук»

**Что сейчас:** `_combine_sync()` в `audio_processor.py:114` просто склеивает сегменты без нормализации. Каждый сегмент Yandex рендерит с разным уровнем громкости.

**Что добавить:** после `combined = …` применить нормализацию:

```python
from pydub.effects import normalize, compress_dynamic_range

def _combine_sync(self, segments, format, pause_duration) -> bytes:
    combined = AudioSegment.empty()
    for i, seg in enumerate(segments):
        if i > 0:
            combined += AudioSegment.silent(duration=pause_duration)
        combined += seg

    # Нормализация: выравниваем пики и убираем тихие/громкие провалы
    combined = normalize(combined)                      # пик → 0 dBFS
    combined = compress_dynamic_range(combined,         # мягкий компрессор
        threshold=-18.0, ratio=2.5, attack=5.0, release=100.0)

    # ... экспорт как сейчас
```

**Метрика успеха:** все выходные файлы звучат с одинаковой воспринимаемой громкостью.

**Файлы:** `app/audio_processor.py` (~10 строк), `tests/test_audio_processor.py`
**Риск:** низкий (pydub normalize/compress уже в зависимостях)

---

## 4. Semaphore + In-flight Dedup — «надёжность под нагрузкой»

**Что сейчас:** `asyncio.gather(*tasks)` в `synthesis.py:418` шлёт все сегменты параллельно.
При большом тексте → 15–20 одновременных запросов → таймауты и rate limit.

**Что добавить:**

```python
# synthesis.py — на уровне класса
_YANDEX_SEMAPHORE = asyncio.Semaphore(4)   # max 4 concurrent TTS calls
_IN_FLIGHT: dict[str, asyncio.Future] = {}  # hash → Future (dedup)

async def _synthesize_segment_safe(self, text, voice, lang, ...):
    key = _stable_hash(text, voice, lang, speed)
    if key in _IN_FLIGHT:
        logger.debug(f"Dedup hit for {key[:8]}…")
        return await _IN_FLIGHT[key]
    fut = asyncio.get_event_loop().create_future()
    _IN_FLIGHT[key] = fut
    try:
        async with _YANDEX_SEMAPHORE:
            result = await self.yandex_client.synthesize_with_retry(...)
        fut.set_result(result)
        return result
    except Exception as e:
        fut.set_exception(e)
        raise
    finally:
        _IN_FLIGHT.pop(key, None)
```

**Метрика успеха:** нет таймаутов при тексте 2000+ символов (10+ сегментов).

**Файлы:** `app/synthesis.py` (~40 строк), `tests/test_synthesis.py`
**Риск:** средний (async state — тест обязателен)

---

## 5. Actionable Errors — «система умная, не сломалась»

**Что сейчас:** логи есть, но пользователь видит абстрактные «Ошибка синтеза».

**Что добавить:** в `routes_synth.py` — обогащённые user-friendly ошибки:

```python
# Вместо просто raise HTTPException(500, "Synthesis failed")
from .yandex_client import YandexClient

def _enrich_error(e: Exception, voice: str, style: str) -> str:
    if isinstance(e, YandexRateLimitError):
        return "Yandex временно ограничил запросы. Подождите 10–15 секунд и повторите."
    if isinstance(e, YandexAuthError):
        return "Проблема с авторизацией. Проверьте service_account_key.json."
    if isinstance(e, YandexQuotaExceededError):
        return "Превышена квота Yandex SpeechKit. Проверьте лимиты в консоли Yandex Cloud."
    voice_caps = YandexClient._VOICE_ROLE_CAPABILITIES.get(voice.lower(), {})
    if style not in voice_caps and style != "default":
        return f"Голос '{voice}' не поддерживает стиль '{style}'. Переключитесь на: {', '.join(voice_caps)}."
    return str(e)
```

**Файлы:** `app/routes_synth.py` (~30 строк)
**Риск:** нулевой (только текст ошибок)

---

## 6. Auto Voice Recommendation — «лучший голос для вашего текста»

**Что сейчас:** пользователь выбирает голос вручную из списка без подсказок.

**Что добавить:** на бэкенде — `/api/recommend-voice` endpoint:

```python
# Простая эвристика (без ML)
def recommend_voice(text: str, language: str) -> dict:
    length = len(text)
    has_questions = "?" in text
    en_ratio = sum(1 for c in text if c.isascii() and c.isalpha()) / max(len(text), 1)

    if language == "mixed":
        return {"primary": "alena", "secondary": "marina", "reason": "Чёткое произношение в билингвальных текстах"}
    if length > 500:
        return {"primary": "filipp", "secondary": "alena", "reason": "Оптимально для длинных текстов"}
    if has_questions:
        return {"primary": "dasha", "secondary": "alexander", "reason": "Естественная интонация вопросов"}
    return {"primary": "alena", "secondary": "marina", "reason": "Универсальный выбор"}
```

**Файлы:** `app/routes_static.py` (+1 endpoint), `static/js/premium-app.js` (+badge у голосов)
**Риск:** нулевой (read-only endpoint, не влияет на синтез)

---

## 7. A/B Preview — «10 секунд перед полным рендером»

**Что сейчас:** синтез всего текста сразу. Если голос не подошёл — генерим заново.

**Что добавить:** `/synthesize_preview` — синтезирует только первые 150 символов:

```python
@router.post("/synthesize_preview")
async def synthesize_preview(text: str = Form(...), ...):
    preview_text = text[:150].rsplit(" ", 1)[0]  # обрезаем по слову
    # синтез того же текста с теми же параметрами
    # кешируется по hash — если потом пойдёт полный синтез, чанк уже готов
```

На фронте — кнопка "▶ Послушать 10 сек" рядом с каждым пресетом.

**Файлы:** `app/routes_synth.py` (+1 endpoint), `static/js/premium-app.js` (+1 кнопка/пресет)
**Риск:** низкий (новый endpoint, не меняет существующие)

---

## 8. История как Проекты — «рабочий инструмент, не демо»

**Что сейчас:** список файлов в `/files` — имя + дата + скачать.

**Что добавить:** сохранять вместе с файлом параметры синтеза в `database.py`:

```sql
-- новое поле в audio_files
synthesis_params TEXT  -- JSON: {voice, speed, emotion, style, language}
```

На фронте — кнопки «Повторить», «Вариация» (открывает форму с теми же параметрами):

```js
// В fileHistoryItem()
actions: [
    { icon:'🔁', label:'Повторить',  onClick: () => this.loadParamsFromHistory(item) },
    { icon:'✏️', label:'Вариация',   onClick: () => this.loadParamsFromHistory(item, editable=true) },
]
```

**Файлы:** `app/database.py`, `app/routes_synth.py`, `static/js/premium-app.js`
**Риск:** средний (миграция схемы БД — нужен тест и backward compat)

---

## 9. Quality Metrics Dashboard — «улучшаем по фактам»

**Что сейчас:** `app/analytics` в `premium-app.js:419` — есть, но не сохраняется.

**Что добавить:** в `synthesis.py` — логировать в structured JSON:

```python
# В конце SynthesisPipeline.run()
logger.bind(metric=True).info(json.dumps({
    "event": "synthesis_complete",
    "duration_ms": elapsed_ms,
    "segments": len(segments),
    "retries": retry_count,
    "fallback_triggered": fallback_used,
    "language": language,
    "voice": voice,
    "cache_hit": was_cache_hit,
}))
```

Простой `/metrics` endpoint возвращает агрегат за последние 24ч:
p95 latency, % retry, % cache hit, % fallback.

**Файлы:** `app/synthesis.py`, `app/routes_static.py` (+1 endpoint)
**Риск:** нулевой (только логи + агрегация)

---

## 10. «Quality by Default» — лучший профиль из коробки

**Что сейчас:** по умолчанию `style='default'`, `emotion='neutral'`, `useSsml=false`.

**Что изменить:** дефолты при загрузке страницы:

```js
// premium-app.js — applyPreset('audiobook') сразу при init
this.applyPreset('audiobook');   // ← вместо ничего
```

И в `synthesis.py`:
```python
# Если use_ssml не задан и текст > 200 символов — авто-включить
if not use_ssml and len(sanitized_text) > 200:
    use_ssml = True
    logger.info("Auto-enabled SSML for long text (%d chars)", len(sanitized_text))
```

**Файлы:** `static/js/premium-app.js` (1 строка), `app/synthesis.py` (2 строки)
**Риск:** нулевой (fallback нормализации уже есть)

---

## Приоритизированный порядок итераций

```
Итерация 1 — Звучит лучше сразу (без риска)
  [ ] #2  SSML _build_ssml() в yandex_client.py     ← 30 строк, 1 файл
  [ ] #3  Loudness normalization в audio_processor   ← 10 строк, 1 файл
  [ ] #10 Auto SSML + audiobook default              ← 3 строки, 2 файла

Итерация 2 — UX и надёжность
  [ ] #1  Quality Modes UI (расширить пресеты)       ← 2 файла
  [ ] #4  Semaphore + dedup в synthesis.py           ← 1 файл
  [ ] #5  Actionable errors в routes_synth.py        ← 1 файл

Итерация 3 — Продуктовые фичи
  [ ] #6  Auto voice recommendation endpoint         ← 2 файла
  [ ] #7  A/B Preview endpoint                       ← 2 файла
  [ ] #8  История как Проекты (DB миграция)          ← 3 файла
  [ ] #9  Metrics logging + /metrics endpoint        ← 2 файла
```

---

## Что можно сделать прямо сейчас (Итерация 1)

Все три пункта — без изменения публичного API, без риска регрессий:

| Пункт | Файл | Строк | Тест |
|---|---|---|---|
| SSML builder | `app/yandex_client.py` | +30 | `test_yandex_client.py` |
| Normalization | `app/audio_processor.py` | +10 | `test_audio_processor.py` |
| Auto SSML + default preset | `synthesis.py` + `premium-app.js` | +3 | существующие |

Говорите — делаем Итерацию 1 целиком за один проход.

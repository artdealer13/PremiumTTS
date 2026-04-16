# Magnolia TTS — Аудит open-source TTS интеграций
**Дата:** 2026-04-04  
**Контекст:** FastAPI + Jinja2 + bilingual pipeline + Reader Mode (word-level sync)  
**Цель:** Честная оценка, что реально даст прирост качества до защиты

---

## 1. Общий аудит проекта сейчас

### Сильные стороны как веб-приложения-посредника

**Архитектура чистая и расширяемая.**  
`SynthesisPipeline` → `synthesis_engine.py` → `yandex_client.py`. Добавить нового провайдера = написать `NewProviderClient` с тем же интерфейсом (`synthesize_with_retry()`). Регистрация в `TTSService.__init__`. Это не монолит — хорошо.

**Bilingual pipeline — конкурентное преимущество.**  
`lingua-language-detector` → сегментация → отдельный голос на RU/EN сегмент → merge. Ни один web-wrapper вокруг open-source TTS так не умеет из коробки.

**Reader Mode — реальная учебная ценность.**  
`HighlightPlayer` работает на `wordLevel: true` через `segments[{text, language, start_ms, end_ms}]`. Архитектурно готов к любому источнику тайминга — от Yandex, от edge-tts, от WhisperX.

**Кэш + deduplicate in-flight — production-grade подход.**  
`_inflight_requests` с Future-ами, атомарная запись файлов через `.tmp`. Это выше уровня типичной курсовой на порядок.

### Слабые стороны

**Главная слабость Reader Mode — тайминги фиктивные.**  
`_compute_word_alignment()` в `synthesis.py:133–155` делает пропорциональное распределение по символам. Слово «the» (3 символа) в 100-символьном сегменте получает 3% времени. Реальное произношение «the» может занять 15%. Подсветка не синхронна — она предсказуема, но приблизительна.

**v3 фактически заблокирован для API Key.**  
`_should_use_v3()` возвращает `False` при `settings.yandex_api_key`. Если используется API Key — проект всегда на v1. Это уже задокументировано в QUALITY_SPRINT_2026_04_04.md.

**6 лучших голосов недостижимы из UI.**  
`get_voice_definitions()` показывает 3 голоса, в `VOICE_MAP` отсутствует `marina, dasha, kirill, alexander, masha, lera`. Уже задокументировано.

**EN качество ограничено платформой.**  
`john` — единственный EN-голос Yandex SpeechKit. Это не баг проекта, это ограничение провайдера.

---

## 2. Оценка open-source решений

### 2.1 Fish Speech (S2 Pro / v1.5)

**Что это:**  
State-of-the-art open-source TTS (2024–2025). Многоязычный, поддерживает клонирование голоса, Russian language есть в обучающем датасете.

**Совместимость с архитектурой:**  
Можно написать `FishSpeechClient` по аналогии с `yandex_client.py`. Fish Speech поднимается как отдельный HTTP-сервер (Docker или Python). Эндпоинт: `POST /v1/tts`. Теоретически — дроп-ин замена.

**Прирост качества:**  
- EN: ★★★★★ — сильно превосходит `john`. Один из лучших open-source EN голосов.
- RU: ★★★☆☆ — приемлемо, но ниже Yandex v3 `alena`/`kirill` на учебных текстах. Русская просодия у Fish Speech заметно хуже нативного Yandex.

**Word-level timestamps:**  
**Отсутствуют.** Fish Speech возвращает только аудио. Reader Mode по-прежнему будет работать на character-weighted approximation.

**Сложность интеграции: 8/10**  
Сколько дней: **7–10 дней** минимум (с тестами и без срыва Reader Mode).

**GPU-требования:**  
- Минимум: 4 GB VRAM (RTX 3060, Apple M2 Pro 16GB unified)  
- Рекомендуется: 8+ GB VRAM для real-time (~3× faster than RT)  
- CPU: синтез 30 секунд текста займёт 2–4 минуты. Для веб-приложения неприемлемо.  
- На M1/M2/M3 Mac через Metal: работает, но медленнее чем на хорошем GPU.

**Плюсы для проекта:**  
- Независимость от Yandex Cloud (нет API-ключа, нет квот)
- EN качество значительно лучше john

**Минусы для проекта:**  
- GPU обязателен для practical latency
- Нет word-level timing → Reader Mode качество не улучшается
- RU качество ниже Yandex v3
- 7–10 дней разработки до защиты — нереально

**Вердикт: Не интегрировать до защиты.**

---

### 2.2 Orpheus-FastAPI (Lex-au/Orpheus-FastAPI)

**Что это:**  
FastAPI-обёртка вокруг Orpheus TTS (SnACG Labs, 3B параметров). Готовый HTTP-сервер с UI.

**Совместимость с архитектурой:**  
Теоретически можно вызывать как внешний сервис. Orpheus-FastAPI предоставляет REST API.

**Прирост качества:**  
- EN: ★★★★★ — эмоционально выразительный, один из лучших EN TTS 2025.  
- RU: **нет поддержки.** Orpheus обучен на английском датасете.

**Word-level timestamps: Нет.**

**Сложность интеграции: 8/10**  
Сколько дней: **5–7 дней** для EN-only.

**GPU-требования:**  
3B модель. Минимум 8 GB VRAM. CPU: неприемлемо медленно.

**Плюсы:**  
Лучший EN голос из существующих open-source решений. Эмоциональная выразительность.

**Минусы:**  
Нет Russian. Для bilingual RU+EN проекта с акцентом на RU учебные тексты — Orpheus закрывает только 20% кейсов.

**Вердикт: Не подходит. Проект RU-first.**

---

### 2.3 js-tts-wrapper

**Что это:**  
JavaScript-библиотека, абстрагирующая несколько TTS API (Microsoft Azure, Google, ElevenLabs, browser Speech Synthesis API).

**ВАЖНО — распространённое заблуждение:**  
`js-tts-wrapper` — это **не TTS-движок**, это обёртка вокруг существующих API/браузерного синтеза. Качество зависит от выбранного backend.

**Что реально интересно в ней:**  
Browser's Web Speech API (`window.speechSynthesis`) через `js-tts-wrapper` выдаёт **настоящие word-boundary события** через `SpeechSynthesisUtterance.onboundary`. Это РЕАЛЬНЫЕ тайминги слов, не approximation.

**Но есть проблема:**  
Браузерный TTS (даже через Edge Neural на Windows/Mac) заменяет Yandex Audio. Качество RU в браузерном TTS — ниже Yandex v3 `alena`. Придётся выбирать: лучший Reader Mode синк ИЛИ лучшее качество аудио.

**Совместимость с архитектурой:**  
Потребует рефакторинга фронтенда. Сейчас `HighlightPlayer` принимает `audioUrl` и `segments[{start_ms, end_ms}]` — то есть тайминги с сервера. При переходе на браузерный TTS: аудио генерируется на клиенте, тайминги тоже на клиенте. Бэкенд `/synthesize_v2` не нужен. Это большая архитектурная ломка.

**Сложность интеграции: 6/10 для простого кейса, 9/10 для гибридного RU(Yandex)+EN(browser)**

**Вердикт: Не интегрировать.** Правильный подход к реальным таймингам — см. раздел 2.7 ниже.

---

### 2.4 Chatterbox (Resemble AI)

**Что это:**  
Open-source TTS от Resemble AI, 2025. Специализируется на клонировании голоса и эмоциональной выразительности.

**Совместимость:**  
Python API. Можно написать `ChatterboxClient`.

**Прирост качества:**  
- EN: ★★★★☆ — высокое, голосовое клонирование впечатляет
- RU: ★★☆☆☆ — ограниченная поддержка, артефакты на нестандартных фонемах

**Word-level timestamps: Нет.**

**GPU:** 6–8 GB VRAM. CPU: неприемлемо.

**Вердикт: Не подходит.** Причины те же, что Fish Speech, при худшем RU качестве.

---

### 2.5 Kokoro-82M

**Что это:**  
Очень лёгкая TTS-модель (82M параметров). Главное преимущество — работает на CPU.

**Совместимость:**  
Python, ONNX экспорт. Есть WASM-версия для браузера.

**Прирост качества:**  
- EN: ★★★☆☆ — приемлемо, но ниже Yandex v3 и ElevenLabs
- RU: **нет.** Kokoro — English only (с экспериментальными Japanese/Chinese).

**Word-level timestamps: Нет.**

**GPU:** Не нужен (это его суперсила).

**Сложность интеграции: 4/10** — API простой, ONNX стандарт.

**Плюсы:**  
Единственная модель из списка, которая работает без GPU. Browser-deployable через WASM.

**Минусы:**  
Нет Russian. Для этого проекта — бесполезна как основной движок.

**Вердикт: Нет.** Нет Russian = нет смысла.

---

### 2.6 Другие актуальные open-source TTS 2026

**CosyVoice 2.0 (Alibaba, 2025)**  
- Multilingual включая RU (через CosyVoice-300M-Instruct)
- Voice cloning, zero-shot synthesis
- GPU: 4+ GB VRAM
- RU качество: ★★★☆☆ — лучше Fish Speech для RU, но ниже Yandex v3
- Word timing: нет

**ParlerTTS (HuggingFace, 2024)**  
- Text-conditioned synthesis ("Speak clearly with a female voice")
- EN only
- Не подходит

**StyleTTS 2**  
- EN, высокое качество
- Нет RU
- Не подходит

**Matcha-TTS**  
- Fast flow-matching synthesis
- EN-first, ограниченный RU
- Нет word timing

---

### 2.7 Что реально решает проблему Reader Mode — `edge-tts`

**Это не из списка запроса, но это лучший вариант для проекта.**

**Что это:** Python-пакет `edge-tts` (обратная инженерия Microsoft Edge Neural TTS API).

```bash
pip install edge-tts
```

**Почему это важно:**  
`edge-tts` через `SubMaker` возвращает **реальные word-level timestamps** — не approximation, а фактическое время произношения каждого слова из Microsoft's нейросети.

**Голоса:**
- RU: `ru-RU-SvetlanaNeural` ★★★★☆, `ru-RU-DmitryNeural` ★★★☆☆
- EN: `en-US-AriaNeural` ★★★★★, `en-US-GuyNeural` ★★★★★
- Общий список: 300+ голосов, 100+ языков

**Качество:**  
- RU: сравнимо с Yandex v3 `alena`. Microsoft тренировала отдельную нейросеть на RU.  
- EN: **значительно** превосходит Yandex `john`. Comparable with ElevenLabs tier.

**Word timestamps в ответе:**
```python
import edge_tts, asyncio

async def synthesize_with_timing(text: str, voice: str):
    communicate = edge_tts.Communicate(text, voice)
    submaker = edge_tts.SubMaker()
    audio_chunks = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.append(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            # chunk["offset"]   — старт в 100-nanosecond units
            # chunk["duration"] — длительность
            # chunk["text"]     — слово
            submaker.feed(chunk)
    return b"".join(audio_chunks), submaker
```

**Конвертация в формат HighlightPlayer:**
```python
def edge_submaker_to_segments(submaker, text: str, language: str) -> list[dict]:
    """Convert edge-tts SubMaker to HighlightPlayer segment format."""
    segments = []
    for item in submaker.entries:
        start_ms  = item.offset // 10_000      # 100ns → ms
        end_ms    = start_ms + item.duration // 10_000
        segments.append({
            "text": item.word,
            "language": language,
            "start_ms": start_ms,
            "end_ms": end_ms,
        })
    return segments
```

**Совместимость с HighlightPlayer:**  
`player.load(audioUrl, segments)` принимает тот же формат. **Нулевые изменения фронтенда.**

**GPU:** Не нужен. Чистые HTTP-запросы к Microsoft серверам.

**Сложность интеграции: 3/10**  
Написать `EdgeTTSClient` по аналогии с `yandex_client.py` — один файл ~100 строк.

**Риски:**  
- Неофициальный API. Microsoft не декларирует стабильность. Может сломаться.
- ToS: для production запрещено, для курсовой работы — приемлемо.
- Latency: зависит от Microsoft серверов. Обычно 200–500ms первый чанк.

---

## 3. Рекомендуемый лучший стек

### Основной провайдер — остаётся Yandex SpeechKit v3

**Причины:**
1. Лучшее RU качество среди всех рассмотренных вариантов (нативная нейросеть).
2. v3 уже интегрирован — надо только снять ограничение API Key.
3. Стабильный официальный API с SLA.
4. Голоса `alena, kirill, marina` после исправления багов дадут рост качества без новой интеграции.

### Опциональное дополнение — `edge-tts` для EN + реальный Reader Mode

| | Yandex SpeechKit v3 | + edge-tts |
|--|--|--|
| RU качество | ★★★★☆ | без изменений (Yandex) |
| EN качество | ★★☆☆☆ (john) | ★★★★★ (AriaNeural) |
| Reader Mode точность | ★★★☆☆ (approximation) | ★★★★★ (real timestamps) |
| GPU | нет | нет |
| Сложность | — | 3/10, ~1 день |

**Итог:** Если добавить только одно — `edge-tts`. Даёт и лучший EN, и реальные word timestamps.

---

## 4. План интеграции `edge-tts`

### Этап 1 — День 1: EdgeTTSClient

**Файл создать:** `app/edge_tts_client.py`

```python
"""Microsoft Edge TTS client — word-level timing + high quality EN/RU."""
import asyncio
import edge_tts
from loguru import logger
from .exceptions import SynthesisError

EDGE_VOICES = {
    "ru-RU": {
        "svetlana": "ru-RU-SvetlanaNeural",
        "dmitry":   "ru-RU-DmitryNeural",
    },
    "en-US": {
        "aria": "en-US-AriaNeural",
        "guy":  "en-US-GuyNeural",
        "jenny": "en-US-JennyNeural",
    },
}
DEFAULT_EDGE_VOICES = {"ru-RU": "svetlana", "en-US": "aria"}


class EdgeTTSClient:
    """Client for Microsoft Edge Neural TTS — returns audio + word timestamps."""

    async def synthesize_with_timing(
        self,
        text: str,
        voice_id: str,     # e.g. "ru-RU-SvetlanaNeural"
        speed: float = 1.0,
    ) -> tuple[bytes, list[dict]]:
        """
        Returns:
            audio_bytes: MP3 audio
            word_segments: [{text, start_ms, end_ms}]
        """
        rate = f"+{int((speed - 1) * 100)}%" if speed != 1.0 else "+0%"
        communicate = edge_tts.Communicate(text, voice_id, rate=rate)
        submaker = edge_tts.SubMaker()
        audio_chunks = []

        try:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_chunks.append(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    submaker.feed(chunk)
        except Exception as e:
            logger.error(f"EdgeTTS synthesis failed: {e}")
            raise SynthesisError(f"EdgeTTS error: {e}") from e

        audio_bytes = b"".join(audio_chunks)
        word_segments = [
            {
                "text": entry.word,
                "start_ms": entry.offset // 10_000,
                "end_ms": (entry.offset + entry.duration) // 10_000,
            }
            for entry in submaker.entries
        ]
        return audio_bytes, word_segments
```

**Файл изменить:** `config/requirements.txt` — добавить:
```
edge-tts==6.1.12  # Microsoft Edge Neural TTS client
```

---

### Этап 2 — День 2: Регистрация провайдера

**Файл изменить:** `app/settings.py`

Добавить поле:
```python
tts_provider_edge: bool = Field(
    default=False,
    description="Use edge-tts for EN segments in mixed mode"
)
```

**Файл изменить:** `app/services/synthesis_engine.py`

В `synthesize_segments()`: при `language == "en-US"` и `settings.tts_provider_edge = True` — вызывать `EdgeTTSClient` вместо `yandex_client`. Тайминги из `word_segments` передавать напрямую в `timed_segments`, минуя `_compute_word_alignment()`.

**Файл изменить:** `app/voice_manager.py`

Добавить edge-tts голоса в `get_voice_definitions()` как отдельный tier с пометкой «Edge Neural».

---

### Этап 3 — День 3: Интеграция в Reader Mode

**Файл изменить:** `app/synthesis.py:133–155` — `_compute_word_alignment()`

Добавить проверку: если `timed_segment` уже содержит word-level данные (из EdgeTTSClient), не применять approximation — использовать напрямую.

```python
@staticmethod
def _compute_word_alignment(timed_segments):
    result = []
    for seg in timed_segments:
        # If segment already has word-level timing (from edge-tts), use as-is
        if seg.get("word_level"):
            result.append({
                "word": seg["text"],
                "start_ms": seg["start_ms"],
                "end_ms": seg["end_ms"],
                "lang": seg.get("language", "ru"),
            })
            continue
        # Otherwise: character-weighted approximation (Yandex fallback)
        words = seg["text"].split()
        # ... existing logic ...
    return result
```

**Файл изменить:** `templates/premium_index.html` + `static/js/app.js`

Добавить в UI выбор провайдера для EN: `[Yandex John] [Edge Aria]` — radio/toggle в voice row.

**Проверка:**
```bash
./scripts/safe_check.sh
# Ручной тест mixed:
# "Метод gradient descent используется в machine learning"
# RU сегменты: Yandex alena → approximation timing
# EN сегменты: Edge aria → REAL word timestamps
# Визуально: EN подсветка точнее RU подсветки — это ожидаемо
```

---

## 5. Риски и подводные камни

### По скорости синтеза

| Провайдер | Latency первого чанка | Стриминг |
|-----------|----------------------|---------|
| Yandex v3 | 200–800ms | Нет (full audio) |
| edge-tts | 100–400ms | Да (chunked) |
| Fish Speech (CPU) | 30–120 секунд | Нет |
| Fish Speech (GPU 8GB) | 1–3 секунды | Нет |

### По GPU-требованиям

**Ни один из рекомендуемых вариантов GPU не требует:**
- Yandex SpeechKit: облако, не нужен
- edge-tts: облако Microsoft, не нужен

Все GPU-требующие варианты (Fish Speech, Orpheus, Chatterbox) — **нереальны для курсовой** без выделенного сервера или мощного Mac Studio.

### По совместимости с Reader Mode

| Вариант | Word timing | Изменения HighlightPlayer |
|---------|-------------|--------------------------|
| Yandex v3 (сейчас) | Approximation | Нет |
| + edge-tts EN | РЕАЛЬНЫЕ для EN | Нет (тот же формат) |
| Fish Speech | Нет (approximation) | Нет |
| Browser Web Speech | РЕАЛЬНЫЕ, но браузер генерирует аудио | Полный рефакторинг фронтенда |

### По надёжности

- `edge-tts` — неофициальный API, может сломаться. Всегда держать Yandex как fallback.
- Fish Speech — open-source, нет SLA, версии меняются часто.
- Yandex SpeechKit — официальный, SLA, стабильный.

---

## 6. Итоговая рекомендация

### Что делать прямо сейчас (первые 3 шага)

**Шаг 1 — Сегодня (1 час): исправить 4 бага качества в коде**

Это даст немедленный прирост качества без новых зависимостей:
1. `app/voice_manager.py` — добавить `marina, dasha, kirill, alexander, masha, lera` в `VOICE_MAP`
2. `app/yandex_client.py:278` — убрать `if settings.yandex_api_key: return False`
3. `app/settings.py:101` — `default_format = "oggopus"` вместо `"lpcm"`
4. `app/voice_manager.py:26` — `DEFAULT_VOICES["ru-RU"] = "alena"` вместо `"jane"`

Детали: см. [QUALITY_SPRINT_2026_04_04.md](QUALITY_SPRINT_2026_04_04.md)

**Шаг 2 — Завтра (1 день): интегрировать `edge-tts` для EN**

```bash
pip install edge-tts
```

Создать `app/edge_tts_client.py` (см. Этап 1 выше).  
Задействовать для EN сегментов в mixed mode.  
Результат: EN качество поднимается с ★★☆ до ★★★★★, word timing становится реальным для EN.

**Шаг 3 — Послезавтра: документировать решение**

Написать `docs/V3_STATUS.md` (уже упомянут в QUALITY_SPRINT):  
- Какая версия API используется и почему  
- Почему Yandex v3 выбран как основной провайдер  
- Почему open-source GPU-модели не применяются (честная аргументация)  
- edge-tts: статус, голоса, зачем нужен

---

### Финальная таблица сравнения

| Решение | RU ★ | EN ★ | Reader Mode | GPU | Дней | Рекомендация |
|---------|------|------|-------------|-----|------|-------------|
| **Yandex v3 (после багфикса)** | ★★★★☆ | ★★☆☆☆ | Approximation | Нет | 1 ч | **✓ Делать сейчас** |
| **+ edge-tts EN** | ★★★★☆ | ★★★★★ | Real EN timing | Нет | 1 д | **✓ Опционально** |
| Fish Speech v1.5 | ★★★☆☆ | ★★★★★ | Approximation | 4–8GB | 7–10 д | ✗ Не до защиты |
| Orpheus-FastAPI | нет | ★★★★★ | Нет | 8GB | 5–7 д | ✗ Нет RU |
| js-tts-wrapper | — | — | Real, но браузер = рефакторинг | Нет | 3–5 д | ✗ Архитектурная ломка |
| Chatterbox | ★★☆☆☆ | ★★★★☆ | Нет | 6–8GB | 7–10 д | ✗ Нет RU |
| Kokoro-82M | нет | ★★★☆☆ | Нет | Нет | 3–4 д | ✗ Нет RU |

**Чёткий вывод:**  
Проект является RU-first bilingual TTS-оболочкой. Ни один из рассмотренных GPU-requiring open-source движков не превосходит Yandex SpeechKit v3 по RU качеству. Интеграция любого из них до защиты — неоправданный риск. Единственное разумное дополнение — `edge-tts` для EN сегментов (без GPU, реальные word timestamps, 1 день работы).

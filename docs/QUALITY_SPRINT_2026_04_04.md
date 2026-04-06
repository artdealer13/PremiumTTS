# Magnolia TTS — Quality Sprint: Максимальное качество синтеза
**Дата:** 2026-04-04  
**Цель:** Выжать максимум из Yandex SpeechKit — приблизиться к ElevenLabs-уровню  
**Принцип:** Сначала исправить критические баги качества, потом тюнинг

---

## 0. Критический ответ на вопрос «перейти на SpeechKit API?»

**Не нужно. Проект УЖЕ использует Yandex SpeechKit.**  
Эндпоинт `tts.api.cloud.yandex.net` — это и есть SpeechKit. В проекте есть и v1, и v3 пути.  
Реальная проблема не в том, что используется «не та» платформа — а в том, что **6 лучших нейросетевых голосов сейчас физически недостижимы** из-за багов в коде.

---

## 1. Качественный потолок: чего можно достичь

| | Yandex SpeechKit v3 | ElevenLabs |
|--|--|--|
| **RU (нейросеть)** | ★★★★☆ — конкурентен, нативные модели | ★★★★★ |
| **EN** | ★★☆☆☆ — только `john` (v1, старый) | ★★★★★ |
| **Mixed RU+EN** | RU хорошо, EN ограничен | Любой язык одинаково |
| **Роли/стили** | 7 голосов × 2–3 роли | Настраиваемые клоны |
| **Цена** | Бесплатный tier + дёшево | Дорого |

**Вывод:** Для проекта защиты (акцент на RU+mixed учебные тексты) — Yandex SpeechKit v3 с правильными голосами и настройками вполне достаточен. Перехода на другой провайдер не нужно.  
EN остаётся слабым местом — это **ограничение Yandex**, не проекта.

---

## 2. Четыре критических бага качества (найдены в коде)

### Баг 1 — КРИТИЧЕСКИЙ: 6 лучших голосов недоступны для выбора

**Файл:** `app/voice_manager.py`

Голоса `marina`, `dasha`, `kirill`, `alexander`, `masha`, `lera` есть в `VOICE_ROLE_CAPABILITIES` (v3 нейросетевые) — но **отсутствуют в `VOICE_MAP`**.

```python
# ТЕКУЩИЙ КОД (строки 13-24):
VOICE_MAP = {
    "ru-RU": {
        "jane": "jane",
        "filipp": "filipp",
        "ermil": "ermil",
        "zahar": "zahar",
        "oksana": "oksana",
        "alena": "alena",
        # marina, dasha, kirill, alexander, masha, lera — ОТСУТСТВУЮТ
    },
```

Если пользователь каким-то образом отправит `voice=marina` — `get_voice_for_language()` вернёт `DEFAULT_VOICES["ru-RU"] = "jane"`. Лучшие голоса молча деградируют до худшего.

**Исправление:**
```python
VOICE_MAP = {
    "ru-RU": {
        # v3 Premium Neural (рекомендуются)
        "alena":     "alena",
        "marina":    "marina",
        "dasha":     "dasha",
        "kirill":    "kirill",
        "alexander": "alexander",
        "masha":     "masha",
        "lera":      "lera",
        # v1 Legacy (оставить для совместимости)
        "jane":   "jane",
        "filipp": "filipp",
        "ermil":  "ermil",
        "zahar":  "zahar",
        "oksana": "oksana",
    },
    "en-US": {"john": "john"},
}

DEFAULT_VOICES = {"ru-RU": "alena", "en-US": "john"}  # alena, не jane
```

---

### Баг 2 — КРИТИЧЕСКИЙ: API Key пользователи никогда не получают v3

**Файл:** `app/yandex_client.py:276–282`

```python
# ТЕКУЩИЙ КОД:
def _should_use_v3(self, normalized_voice: str, effective_role: str) -> bool:
    # Keep API key flow on v1 for now to avoid changing auth contract.
    if settings.yandex_api_key:
        return False   # ← API key = ВСЕГДА v1, никогда v3
    if not effective_role:
        return False
    return normalized_voice in self._VOICE_ROLE_CAPABILITIES
```

API v3 поддерживает `Api-Key` аутентификацию. Это **ложное ограничение** — закомментированное «for now» стало постоянным.

**Исправление:**
```python
def _should_use_v3(self, normalized_voice: str, effective_role: str) -> bool:
    if not effective_role:
        return False
    return normalized_voice in self._VOICE_ROLE_CAPABILITIES
```

Дополнительно: метод `_synthesize_v3` уже принимает `iam_token` — нужно научить его также принимать `api_key`. В `_synthesize_v3` заменить заголовок:

```python
# Было:
headers = {
    "Authorization": f"Bearer {iam_token}",
    ...
}

# Стало:
if settings.yandex_api_key:
    api_key_auth_type = self._resolve_api_key_auth_type(
        os.environ.get("YANDEX_API_KEY_HEADER", "Api-Key")
    )
    auth_val = f"{api_key_auth_type} {settings.yandex_api_key}"
else:
    auth_val = f"Bearer {iam_token}"

headers = {
    "Authorization": auth_val,
    "Content-Type": "application/json",
    "x-client-request-id": str(uuid.uuid4()),
}
```

---

### Баг 3 — ВАЖНЫЙ: UI предлагает только 3 из 10 доступных голосов

**Файл:** `app/voice_manager.py:46–80`

`get_voice_definitions()` показывает только `jane, filipp, ermil` для RU и `john` для EN. Семь нейросетевых голосов (включая лучшие) скрыты от пользователя.

**Исправление — новый `get_voice_definitions()`:**
```python
def get_voice_definitions(self):
    return {
        "ru-RU": {
            "voices": [
                # Premium Neural v3 (рекомендуется)
                {
                    "id": "alena", "name": "Алёна",
                    "gender": "female", "tier": "premium",
                    "description": "Нейросетевой голос · нейтральный/дружелюбный",
                    "roles": ["neutral", "good"],
                },
                {
                    "id": "marina", "name": "Марина",
                    "gender": "female", "tier": "premium",
                    "description": "Нейросетевой голос · шёпот/дружелюбный",
                    "roles": ["neutral", "whisper", "friendly"],
                },
                {
                    "id": "dasha", "name": "Даша",
                    "gender": "female", "tier": "premium",
                    "description": "Нейросетевой голос · живой/позитивный",
                    "roles": ["neutral", "cheerful", "friendly"],
                },
                {
                    "id": "kirill", "name": "Кирилл",
                    "gender": "male", "tier": "premium",
                    "description": "Нейросетевой голос · строгий/чёткий",
                    "roles": ["neutral", "strict", "cheerful"],
                },
                {
                    "id": "alexander", "name": "Александр",
                    "gender": "male", "tier": "premium",
                    "description": "Нейросетевой голос · нейтральный/позитивный",
                    "roles": ["neutral", "cheerful"],
                },
                {
                    "id": "masha", "name": "Маша",
                    "gender": "female", "tier": "premium",
                    "description": "Нейросетевой голос · позитивный/строгий",
                    "roles": ["cheerful", "strict", "friendly"],
                },
                {
                    "id": "lera", "name": "Лера",
                    "gender": "female", "tier": "premium",
                    "description": "Нейросетевой голос · нейтральный/дружелюбный",
                    "roles": ["neutral", "friendly"],
                },
                # Legacy v1 (совместимость)
                {
                    "id": "filipp", "name": "Филипп",
                    "gender": "male", "tier": "standard",
                    "description": "Стандартный голос для длинных текстов",
                    "roles": [],
                },
            ]
        },
        "en-US": {
            "voices": [
                {
                    "id": "john", "name": "John",
                    "gender": "male", "tier": "standard",
                    "description": "Единственный EN-голос Yandex SpeechKit",
                    "roles": [],
                },
            ]
        },
    }
```

---

### Баг 4 — ВАЖНЫЙ: формат по умолчанию — LPCM

**Файл:** `app/settings.py:101–102`

```python
default_format: str = Field(
    default="lpcm",  # ← Raw PCM, браузеры не могут напрямую воспроизводить
    ...
)
```

LPCM — несжатый PCM. Файл 1 минуты = ~5 MB. Браузеры воспроизводят его только при правильном MIME-type и не везде. Для веб-приложения это плохой выбор.

**Исправление в `settings.py`:**
```python
default_format: str = Field(
    default="oggopus",
    description="Default audio format: oggopus (recommended), mp3, lpcm"
)
default_sample_rate: str = Field(
    default="48000",
    description="Default sample rate: 48000 (best quality)"
)
```

**Сравнение форматов для TTS:**

| Формат | Качество | Размер 1 мин | Браузер | Рекомендация |
|--------|---------|-------------|---------|-------------|
| OGG Opus 48kHz | ★★★★★ | ~0.3 MB | Все кроме Safari | **Default** |
| MP3 48kHz | ★★★★☆ | ~0.9 MB | Все | Fallback |
| LPCM 48kHz | ★★★★★ | ~5.5 MB | Частично | Только для экспорта |

---

## 3. Лучшие голоса — финальный шортлист

### Для учебных текстов (RU)

| Голос | Тип | Лучшая роль | Для чего |
|-------|-----|-------------|---------|
| **alena** | v3 нейросеть | `neutral` + `good` | Универсальный учебный. Чёткая дикция, естественный темп |
| **kirill** | v3 нейросеть | `neutral` + `strict` | Технические/научные тексты. Мужской, авторитетный |
| **marina** | v3 нейросеть | `neutral` + `whisper` | Длинные тексты. Менее «объявляющий», более разговорный |
| **dasha** | v3 нейросеть | `friendly` | Гуманитарные тексты, ответы ИИ. Живая интонация |

### Для смешанных RU+EN текстов

| Пара | RU | EN | Характеристика |
|------|----|----|--------------|
| **Рекомендуется** | alena | john | Чёткий RU + стандартный EN |
| **Альтернатива** | kirill | john | Технический регистр |

### Голоса, которые убрать из UI

| Голос | Причина |
|-------|---------|
| `jane` | v1, старый, заменена alena/dasha |
| `ermil` | v1, слабая дикция |
| `zahar` | v1, устаревший |
| `oksana` | v1, устаревший |

---

## 4. Параметры для максимального качества

### Оптимальные настройки синтеза

```python
# Учебный текст (RU)
voice = "alena"
format = "oggopus"
sample_rate = "48000"
speed = "0.95"          # Чуть медленнее стандарта — чётче для учебника
emotion = "neutral"
style = "neutral"       # → role="neutral" через _pick_role_from_emotion()
use_ssml = True         # Автоматически для текстов > 300 символов

# Технический текст (RU)
voice = "kirill"
style = "strict"        # → role="strict"
speed = "1.0"

# Ответ ИИ (mixed)
voice_ru = "alena"
voice_en = "john"
speed = "1.0"
# EN сегменты: автоматически × 0.85 = 0.85
```

### SSML — автовключение для длинных текстов

В `app/tts_service.py` или на уровне `SynthesisPipeline.run()`:

```python
# Включать SSML автоматически если текст длиннее порога
AUTO_SSML_CHARS_THRESHOLD = 300

if not use_ssml and len(sanitized_text) > AUTO_SSML_CHARS_THRESHOLD:
    use_ssml = True
    logger.info(f"Auto-enabled SSML for text length {len(sanitized_text)}")
```

Что даёт SSML (из `_build_ssml()` — уже реализовано):
- `<break time="700ms"/>` после абзацев
- `<break time="400ms"/>` после `.!?`
- `<break time="180ms"/>` после `,;:`

Это единственная бесплатная настройка, которая значительно улучшает воспринимаемое качество.

### loudnessNormalizationType

В `_synthesize_v3()` уже установлено `"loudnessNormalizationType": "MAX_PEAK"` — это правильно.  
Для дополнительного улучшения можно изменить на `"LUFS_NORMALIZATION"` (выравнивание по громкости стандарту вещания). Для учебных текстов разницы почти нет, `MAX_PEAK` — хорошо.

---

## 5. Спринт — поэтапный план

### Этап 1 — сегодня (3–4 часа): исправить баги, поставить лучший голос

**Шаг 1.1 — `app/voice_manager.py` (1 час):**
1. Добавить `marina, dasha, kirill, alexander, masha, lera` в `VOICE_MAP["ru-RU"]`
2. Изменить `DEFAULT_VOICES["ru-RU"] = "alena"` (вместо `"jane"`)
3. Заменить `get_voice_definitions()` на полный список из пункта 2 выше

**Шаг 1.2 — `app/yandex_client.py` (1 час):**
1. Удалить блок `if settings.yandex_api_key: return False` из `_should_use_v3()`
2. Добавить поддержку API key в `_synthesize_v3()` (заголовок авторизации)

**Шаг 1.3 — `app/settings.py` (10 мин):**
1. `default_format = "oggopus"` (вместо `"lpcm"`)
2. `default_sample_rate = "48000"` (уже стоит, проверить)

**Проверка:**
```bash
./scripts/safe_check.sh
# Ручной тест:
# 1. Выбрать alena → синтез → проверить что audio воспроизводится (не LPCM ошибка)
# 2. Выбрать kirill → синтез → убедиться что не деградирует до jane
# 3. Mixed текст с alena+john → проверить сегменты
```

---

### Этап 2 — 2–3 дня: SSML + UI голосов + baseline тест

**Шаг 2.1 — Auto-SSML (2 часа):**
- Добавить порог `AUTO_SSML_CHARS_THRESHOLD = 300` в `app/synthesis.py` или `app/tts_service.py`
- При превышении: автоматически `use_ssml = True` перед синтезом
- Добавить тег в карточку результата: «Улучшенная просодия» когда SSML активен

**Шаг 2.2 — UI голосов (3 часа):**
- Обновить фронтенд (`static/js/app.js` или `static/js/modules/voicesUI.js`)
- Добавить визуальное разделение Premium/Standard в dropdown
- Показывать доступные роли как chip-теги под именем голоса
- Default select: `alena` для RU, `john` для EN

**Шаг 2.3 — Baseline тест (1 день):**

Прогнать 3 текста × все 7 premium голосов × 2 роли:

```
Текст 1 (учебный, RU):
"Алгоритм быстрой сортировки основан на стратегии разделяй и властвуй.
На каждом шаге мы выбираем опорный элемент и делим массив на две части."

Текст 2 (ответ ИИ, mixed):
"Метод gradient descent используется для минимизации функции потерь.
На каждой итерации мы обновляем параметры: θ = θ - α·∇L(θ).
Learning rate α контролирует размер шага."

Текст 3 (длинный, RU):
~500 слов из учебника по информатике
```

Для каждого варианта записать субъективную оценку 1–5 по: чёткость, темп, паузы, naturalness.

**Шаг 2.4 — Зафиксировать Go/No-Go:**
По результатам теста написать `docs/V3_STATUS.md`:
```markdown
## Решение по v3
- Голоса на v3: alena, marina, dasha, kirill, alexander, masha, lera
- Голоса на v1: filipp, jane, ermil, zahar, oksana, john
- Статус: Go ✓ — v3 активен для premium голосов
- Лучший голос для учебных текстов (RU): alena/neutral
- Лучший голос для технических текстов (RU): kirill/strict
- EN: john (v1, ограничение платформы)
```

---

### Этап 3 — до защиты: финальная полировка

**Шаг 3.1 — Демо-пресеты (2 часа):**
Добавить 3 пресета в UI (уже есть механика `preset-card`):

| Пресет | Голос | Роль | Скорость | SSML | Для чего |
|--------|-------|------|----------|------|---------|
| **Учебник** | alena | neutral | 0.95 | auto | Учебные тексты, RU |
| **Технический** | kirill | strict | 1.0 | auto | Программирование, алгоритмы |
| **Смешанный** | alena+john | neutral | 1.0 | auto | ИИ-ответы с EN терминами |

**Шаг 3.2 — Валидация в preflight (1 час):**
Добавить предупреждение если: выбран legacy-голос (jane/ermil/zahar/oksana) → «Для лучшего качества рекомендуем alena».

**Шаг 3.3 — Проверка автоматики:**
Убедиться что весь путь работает:
```
1. alena + текст 300+ символов
   → auto SSML=True
   → _should_use_v3() = True (если роль выставлена)
   → _synthesize_v3() с правильным auth
   → OGG Opus 48kHz
   → Reader Mode с подсветкой
```

---

## 6. Что НЕ нужно делать

| Идея | Почему нет |
|------|-----------|
| Перейти на другой TTS провайдер | Yandex v3 для RU конкурентен. Два провайдера = двойная сложность |
| Добавить ElevenLabs для EN сегментов | Другой API ключ, другая стоимость, риск сломать mixed pipeline |
| Waveform визуализация аудио | Не влияет на качество синтеза. Cosmetic только |
| Постобработка аудио (EQ, компрессия) | Yandex loudnessNormalizationType уже нормализует. Не нужно |
| Фонетические словари | Полезно, но трудозатратно. Не успеть до защиты |

---

## 7. Итоговый стек «максимального качества»

```
Provider:    Yandex SpeechKit v3
Auth:        Service Account (IAM) — если API Key, то v3 тоже работает после фикса
Voice RU:    alena (default) | kirill | marina | dasha
Voice EN:    john (единственный, ограничение платформы)
Format:      OGG Opus 48kHz
SSML:        Auto-enabled > 300 chars
Speed RU:    0.95
Speed EN:    0.85 (adaptive factor, уже есть)
Role:        neutral (default) | strict (для kirill) | friendly (для marina/dasha)
Loudness:    MAX_PEAK (уже в v3)
```

**Честная оценка после всех улучшений:**
- RU учебные тексты: ★★★★☆ — профессиональный уровень, близко к ElevenLabs для RU
- EN тексты: ★★★☆☆ — ограничено `john`, слышно что синтез
- Mixed RU+EN: ★★★★☆ — сильный RU, приемлемый EN

Для курсовой работы со специализацией на **RU+mixed учебных текстах** — это более чем достаточно.

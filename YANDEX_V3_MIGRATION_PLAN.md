# Yandex SpeechKit v3 — План миграции

**Цель:** получить реальные роли/эмоции у premium-голосов, SSML-паузы и pitch_shift,
не сломав текущие маршруты и тесты.

---

## Текущее состояние (что уже есть)

```
Frontend  →  routes_synth.py  →  SynthesisPipeline  →  YandexClient.synthesize_with_retry()
                                                               ↓
                                              POST /speech/v1/tts:synthesize  (form-urlencoded)
```

Параметры, которые уже пронизывают весь стек (готовы к v3):

| Параметр | Статус |
|---|---|
| `text` / `ssml` (`use_ssml=bool`) | ✅ пронизан до клиента |
| `style` → v1 `role` | ✅ пронизан, `_pick_role_from_emotion()` уже есть |
| `speed`, `emotion`, `voice`, `language` | ✅ |
| `pitch_shift`, `volume` | ❌ не добавлены нигде |

---

## Что даёт v3

| Фича | v1 | v3 |
|---|---|---|
| `role` у premium (alena, marina, kirill...) | ❌ 400 ошибка или игнор | ✅ работает |
| `pitch_shift` (тональность −1000…+1000 Hz) | ❌ нет | ✅ |
| `volume` | ❌ нет | ✅ |
| SSML паузы `<break>` | ✅ поддерживается | ✅ |
| JSON body (не form) | — | ✅ |
| Loudness normalization | ❌ | ✅ MAX_PEAK / LUFS |

---

## Этапы миграции

### Этап 0 — SSML-паузы (v1, уже сегодня) ⬅ быстрый выигрыш

Инфраструктура `use_ssml` уже есть. Не хватает только строителя SSML.

**Файл:** `app/yandex_client.py` — добавить статический метод `_build_ssml(text)`

```python
@staticmethod
def _build_ssml(text: str) -> str:
    """Wrap plain text in SSML with sentence-boundary breaks."""
    import html
    # Экранируем XML-символы
    safe = html.escape(text)
    # Добавляем паузу после окончания предложений
    safe = re.sub(r'([.!?])\s+', r'\1 <break time="400ms"/> ', safe)
    # Пауза после абзацев
    safe = re.sub(r'\n\s*\n', '\n<break time="700ms"/>\n', safe)
    return f'<speak>{safe}</speak>'
```

Затем в `synthesize()` при `use_ssml=True` вместо сырого текста передаём `_build_ssml(text)`.

**Трогаем:** `app/yandex_client.py` (1 статик-метод + 2 строки)
**Тесты:** `tests/test_yandex_client.py` — добавить `test_build_ssml_*`

---

### Этап 1 — v3 клиент (параллельно v1, fallback) 🔑 главная задача

#### 1.1 Новый метод `_synthesize_v3()` в `YandexClient`

Эндпоинт: `POST https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis`

Body — JSON (не form):
```json
{
  "text": "Привет мир",
  "outputAudioSpec": {
    "containerAudio": { "containerAudioType": "MP3" }
  },
  "hints": [
    { "voice": "alena" },
    { "role": "friendly" },
    { "speed": 1.0 },
    { "pitchShift": 50 }
  ],
  "loudnessNormalizationType": "MAX_PEAK"
}
```

Ответ v3 — бинарный аудиопоток (чистый bytes, без обёртки).

```python
TTS_URL_V3 = "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"

async def _synthesize_v3(
    self,
    text: str,
    voice: str,
    language: str,
    format: str,
    sample_rate: str,
    iam_token: str,
    speed: str = "1.0",
    role: str = "",
    pitch_shift: int = 0,
) -> bytes:
    hints = [{"voice": voice}, {"speed": float(speed)}]
    if role:
        hints.append({"role": role})
    if pitch_shift != 0:
        hints.append({"pitchShift": pitch_shift})

    audio_spec = _build_v3_audio_spec(format, sample_rate)

    body = {
        "text": text,
        "outputAudioSpec": audio_spec,
        "hints": hints,
        "loudnessNormalizationType": "MAX_PEAK",
    }
    headers = {
        "Authorization": f"Bearer {iam_token}",
        "Content-Type": "application/json",
        "x-client-request-id": str(uuid.uuid4()),
    }
    response = await self.client.post(self.TTS_URL_V3, json=body, headers=headers, timeout=60.0)
    # ... обработка ошибок
    return response.content
```

#### 1.2 Логика выбора версии API в `synthesize()`

```python
# Используем v3 если голос поддерживает роли И роль задана
use_v3 = bool(effective_role) and normalized_voice in self._VOICE_ROLE_CAPABILITIES

if use_v3:
    return await self._synthesize_v3(text, voice, language, format, sample_rate, iam_token, speed, effective_role, pitch_shift)
else:
    # fallback v1 (как сейчас)
    return await self._synthesize_v1(...)
```

**Трогаем:** только `app/yandex_client.py`
**Тесты:** `tests/test_yandex_client.py` (mock TTS_URL_V3)

---

### Этап 2 — pitch_shift и volume в стеке (если нужно)

Добавляем параметры через стек:

```
routes_synth.py         pitch_shift: int = Form(0)
                        volume: float = Form(0.0)
        ↓
synthesis.py            передаём в synthesize_with_retry()
        ↓
yandex_client.py        в _synthesize_v3() → hints
```

**Трогаем:** `routes_synth.py`, `synthesis.py`, `yandex_client.py`
**Осторожно:** изменение публичного API routes — нужны тесты

---

### Этап 3 — UI (опционально)

В `premium-app.js` уже есть preset-логика (`style: 'friendly'`).
Добавить slider для `pitch_shift` (−500…+500) и `volume` (−6…+6 dB) в секцию настроек.

---

## Файлы по этапам

| Этап | Файлы | Строк изменений | Риск |
|---|---|---|---|
| 0 — SSML builder | `yandex_client.py` | ~30 | Низкий |
| 1 — v3 клиент | `yandex_client.py`, `test_yandex_client.py` | ~150 | Средний |
| 2 — pitch/volume в стеке | `routes_synth.py`, `synthesis.py`, `yandex_client.py`, `test_api.py` | ~80 | Средний |
| 3 — UI sliders | `premium-app.js`, `premium_index.html` | ~60 | Низкий |

**Итого Этапы 0–2:** 3–4 файла, ~260 строк изменений.

---

## Важные нюансы v3

### Формат аудио
```python
def _build_v3_audio_spec(format: str, sample_rate: str) -> dict:
    if format == "lpcm":
        return {"rawAudio": {"audioEncoding": "LINEAR16_PCM", "sampleRateHertz": int(sample_rate)}}
    ct = {"mp3": "MP3", "oggopus": "OGG_OPUS"}.get(format, "MP3")
    return {"containerAudio": {"containerAudioType": ct}}
```

### Авторизация v3
Та же IAM-токен схема — Bearer в заголовке. Folder ID передаётся как `x-folder-id` заголовок.

### Fallback-стратегия
```
v3 → если 400/422 с "role" не поддерживается → повтор без role через v3
v3 → если 404/503 → fallback к v1
```

### Что НЕ поддерживается в v3
- `emotion` (только `role` через hints)
- Параметры `unsafe_mode` и `folderId` в теле — только заголовки

---

## Рекомендуемый порядок

```
[x] Текущее состояние: role/emotion маппинг добавлен в v1 (yandex_client.py)
[ ] Этап 0: SSML builder + test_build_ssml   ← 1–2 часа
[ ] Этап 1: _synthesize_v3() + роутинг       ← 3–4 часа
[ ] Этап 2: pitch_shift в стеке               ← 1–2 часа (если нужно UI)
[ ] Этап 3: UI sliders                        ← 1 час
```

Начинать с Этапа 0 — нулевой риск, сразу улучшает качество у всех пользователей.

# Voice Parameters API Reference

## Overview

The application now supports advanced voice synthesis parameters through the Yandex SpeechKit API:
- **speed**: Speech rate control (0.1 - 3.0)
- **emotion**: Voice emotional coloring (neutral/good/evil)

## API Endpoint

### POST `/synthesize_premium`

**Method:** POST  
**Content-Type:** multipart/form-data

### Request Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `text` | string | ✅ Yes | - | Text to synthesize |
| `voice` | string | ✅ Yes | "oksana" | Voice name |
| `language` | string | ✅ Yes | "ru-RU" | Language code (ru-RU, en-US, mixed) |
| `format` | string | ✅ Yes | "mp3" | Audio format (mp3, oggopus, lpcm) |
| `sampleRate` | string | ✅ Yes | "48000" | Sample rate (48000, 16000, 8000) |
| `speed` | string | ❌ No | "1.0" | Speech speed (0.1 - 3.0) |
| `emotion` | string | ❌ No | "neutral" | Emotion (neutral, good, evil) |
| `voiceRu` | string | ❌ No | - | Russian voice (for mixed mode) |
| `voiceEn` | string | ❌ No | - | English voice (for mixed mode) |
| `outputType` | string | ❌ No | "combined" | Output type |
| `primaryLanguage` | string | ❌ No | "ru-RU" | Primary language |
| `fileName` | string | ❌ No | - | (Deprecated, auto-generated) |

### Example Request (curl)

```bash
curl -X POST http://127.0.0.1:8084/synthesize_premium \
  -F "text=Привет, это тест синтеза с ускоренной речью!" \
  -F "voice=alena" \
  -F "language=ru-RU" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=1.5" \
  -F "emotion=good"
```

### Example Request (JavaScript)

```javascript
const formData = new FormData();
formData.append('text', 'Hello, this is a test!');
formData.append('voice', 'john');
formData.append('language', 'en-US');
formData.append('format', 'mp3');
formData.append('sampleRate', '48000');
formData.append('speed', '1.2');
formData.append('emotion', 'neutral');

const response = await fetch('/synthesize_premium', {
    method: 'POST',
    body: formData
});

const blob = await response.blob();
```

### Example Request (Python)

```python
import requests

url = "http://127.0.0.1:8084/synthesize_premium"
data = {
    'text': 'Быстрая речь для аудиокниги',
    'voice': 'filipp',
    'language': 'ru-RU',
    'format': 'mp3',
    'sampleRate': '48000',
    'speed': '1.5',
    'emotion': 'neutral'
}

response = requests.post(url, data=data)
with open('output.mp3', 'wb') as f:
    f.write(response.content)
```

## Response

### Success (200 OK)

**Content-Type:** `audio/mpeg` (or `audio/ogg`, `audio/wav` depending on format)

Returns binary audio data.

**Headers:**
- `Content-Disposition: attachment; filename="<generated_filename>.mp3"`
- `Set-Cookie: session_id=<uuid>` (for user tracking)

### Error Responses

| Status | Description | Example |
|--------|-------------|---------|
| 400 | Validation error | Invalid text, voice, format |
| 401 | Authentication error | Invalid Yandex API key/token |
| 429 | Rate limit | Too many requests |
| 500 | Server error | Synthesis failed |

**Error Response Body:**

```json
{
  "detail": "Error message"
}
```

## Speed Parameter

### Valid Range
- **Minimum:** 0.1 (very slow, 10% of normal speed)
- **Maximum:** 3.0 (very fast, 300% of normal speed)
- **Default:** 1.0 (normal speed)

### Recommended Values

| Use Case | Speed | Description |
|----------|-------|-------------|
| Language learning | 0.6 - 0.8 | Clear pronunciation |
| Normal listening | 0.9 - 1.1 | Natural speech |
| Audiobooks | 1.2 - 1.8 | Faster consumption |
| Speed reading | 1.8 - 2.5 | Maximum comprehension speed |

### Quality Notes

- **Below 0.6x:** May produce audio artifacts (stretching)
- **Above 2.5x:** Clarity may decrease
- **Optimal range:** 0.7x - 1.8x for best quality

## Emotion Parameter

### Valid Values

| Value | Description | Use Case |
|-------|-------------|----------|
| `neutral` | Neutral intonation (default) | News, documentation, formal text |
| `good` | Friendly, warm intonation | Children's stories, greetings, positive content |
| `evil` | Strict, serious intonation | Warnings, alerts, dramatic content |

### Voice Support

- **Premium voices (alena, filipp):** Full emotion support, noticeable difference
- **Standard voices (oksana, etc.):** Limited emotion effect
- **English voices (john, lea):** Emotion support varies

### Mixed Mode Behavior

When `language=mixed`, the same emotion is applied to all segments (both Russian and English).

## Data Flow

```
Frontend (premium-app.js)
    ↓ FormData with speed & emotion
FastAPI Endpoint (/synthesize_premium)
    ↓ Extract parameters
SynthesisPipeline.run()
    ↓ Pass to synthesis
_synthesize_segments()
    ↓ For each segment
YandexClient.synthesize_with_retry()
    ↓ Retry logic (3 attempts)
YandexClient.synthesize()
    ↓ HTTP POST with data
Yandex SpeechKit API
    ↓ Audio bytes
← Return audio file
```

## Implementation Details

### Frontend

File: `static/js/premium-app.js`

```javascript
const speed = document.getElementById('speed')?.value || '1.0';
const emotion = document.getElementById('emotion')?.value || 'neutral';
formData.append('speed', speed);
formData.append('emotion', emotion);
```

### Backend Endpoint

File: `app/tts_service.py`

```python
@self.app.post("/synthesize_premium")
async def synthesize(
    speed: str = Form("1.0"),
    emotion: str = Form("neutral"),
    # ... other params
):
    output_path, filename = await self.pipeline.run(
        # ... other params
        speed=speed,
        emotion=emotion,
    )
```

### Pipeline

File: `app/synthesis.py`

```python
async def run(
    self,
    speed: str = "1.0",
    emotion: str = "neutral",
    # ... other params
) -> Tuple[Path, str]:
    # Pass to _synthesize_segments
    audio_chunks, errors = await self._synthesize_segments(
        # ... other params
        speed, emotion
    )
```

### Yandex Client

File: `app/yandex_client.py`

```python
async def synthesize(
    self, 
    speed: str = "1.0",
    emotion: str = "neutral",
    # ... other params
) -> bytes:
    data = {
        "text": text,
        "speed": speed,
        "emotion": emotion,
        # ... other fields
    }
    response = await self.client.post(self.TTS_URL, headers=headers, data=data)
```

## Testing

### Unit Tests

All existing tests pass (129/129):
```bash
pytest tests/ -v
```

### Integration Test

```bash
./test_voice_params.sh
```

Tests 6 scenarios:
1. Normal speed (1.0x), neutral emotion
2. Slow speed (0.7x), good emotion
3. Fast speed (1.5x), neutral emotion
4. Normal speed (1.0x), evil emotion
5. Very fast (2.0x), good emotion
6. English (1.2x), neutral emotion

### Manual Testing

```bash
# Start server
./start_premium.sh

# Test in another terminal
curl -X POST http://127.0.0.1:8084/synthesize_premium \
  -F "text=Test text" \
  -F "voice=alena" \
  -F "language=ru-RU" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=1.5" \
  -F "emotion=good" \
  -o test.mp3
```

## Browser Support

UI controls (range slider, select) work in:
- ✅ Chrome 90+
- ✅ Firefox 88+
- ✅ Safari 14+
- ✅ Edge 90+

## Logging

Speed and emotion parameters are logged at INFO level:

```
INFO: Synthesis: lang=ru-RU, voice=alena, voice_ru=alena, voice_en=alena, speed=1.5, emotion=good
INFO: Synthesize: text_len=50, voice=alena, lang=ru-RU, format=mp3, speed=1.5, emotion=good
```

## Security Notes

- Parameters are validated by Yandex API (no client-side validation needed)
- Speed/emotion values are passed as strings to API
- No SQL injection risk (parameters not used in DB queries)
- No XSS risk (audio output, not rendered in HTML)

## Performance

- **Speed parameter:** Does NOT affect API response time, only audio duration
- **Emotion parameter:** Minimal impact on processing time
- **Mixed mode:** Speed/emotion applied to all segments uniformly

## Limitations

1. Emotion effect varies by voice (best in premium Russian voices)
2. Very low (<0.5x) or very high (>2.5x) speeds may degrade quality
3. Emotion not customizable per segment in mixed mode

## Future Enhancements

Possible improvements:
- [ ] Per-segment speed control in mixed mode
- [ ] Additional emotions (sad, angry, surprised)
- [ ] Pitch control
- [ ] Volume normalization
- [ ] Speed/emotion presets (e.g., "audiobook", "warning", "tutorial")

## References

- [VOICE_PARAMETERS.md](VOICE_PARAMETERS.md) - Technical documentation
- [VOICE_QUICK_START.md](VOICE_QUICK_START.md) - User guide
- [Yandex SpeechKit API Docs](https://cloud.yandex.ru/docs/speechkit/)

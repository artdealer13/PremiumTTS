# Yandex SpeechKit v3 — API Format & Parameter Mapping

**Status:** Documentation for Sprint 1.2  
**Created:** 2026-04-04  
**Baseline:** Yandex Cloud Documentation + existing YANDEX_V3_MIGRATION_PLAN.md

---

## 1. API Endpoints

### v1 (Current)
```
POST https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize
Content-Type: application/x-www-form-urlencoded

Request body: form fields (voice, text, language, speed, emotion, role, etc.)
Response: Binary MP3/OGG audio + Content-Type header
```

### v3 (Target)
```
POST https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis
Content-Type: application/json
Authorization: Bearer <IAM_TOKEN>

Request body: JSON with "text", "outputAudioSpec", "hints", "loudnessNormalizationType"
Response: Binary audio stream (MP3/OGG/LINEAR16 PCM)
```

---

## 2. Parameter Mapping v1 → v3

### Core Parameters

| Parameter | v1 | v3 | Type | Notes |
|-----------|----|----|------|-------|
| **text** | Form field | `"text"` in body | string | Same plain text |
| **voice** | Form field | `hints[{voice: "..."}]` | string | Moved to hints array |
| **language** | Form field | Not explicitly in core body | string | Inferred from hints or separate field |
| **speed** | Form field | `hints[{speed: 1.0}]` | float | 0.5–3.0 range same, moved to hints |
| **emotion** | Form field | **NOT in v3** | — | Removed (use role instead) |
| **role** | Form field | `hints[{role: "..."}]` | string | Explicitly in hints, better support |
| **ssml / useSsml** | Form field (bool) | `"text"` + SSML markup | string | Used directly in text, no flag needed |

### Advanced Parameters (v3 Only)

| Parameter | v3 | Type | Range | Notes |
|-----------|----|----|-------|-------|
| **pitchShift** | `hints[{pitchShift: ...}]` | int | −100 to +100 | Semitones (or Hz, TBD from Yandex docs) |
| **volume** | `hints[{volume: ...}]` | float | −6 to +6 dB | Not in v1, v3 only |
| **loudnessNormalization** | `"loudnessNormalizationType"` | enum | "MAX_PEAK" / "LUFS" | Loudness normalization mode |

### Audio Format Configuration

#### v1
```
format=mp3 / format=ogg  (Form field)
sampleRate=22050 / 48000  (Form field, optional)
```

#### v3
```
"outputAudioSpec": {
  "containerAudio": {
    "containerAudioType": "MP3" | "OGG_OPUS"
  }
}
// OR for raw PCM:
"outputAudioSpec": {
  "rawAudio": {
    "audioEncoding": "LINEAR16_PCM",
    "sampleRateHertz": 22050 | 48000
  }
}
```

---

## 3. Request/Response Examples

### v1 Request (Form-Encoded)

```
POST /speech/v1/tts:synthesize

text=Привет+мир&voice=alena&language=ru-RU&speed=1.0&emotion=good&format=mp3
```

### v3 Request (JSON)

```json
POST /tts/v3/utteranceSynthesis
{
  "text": "Привет мир",
  "outputAudioSpec": {
    "containerAudio": {
      "containerAudioType": "MP3"
    }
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

### v1 Response

```
HTTP/1.1 200 OK
Content-Type: audio/mpeg
Content-Length: 5432

[binary MP3 stream]
```

### v3 Response

```
HTTP/1.1 200 OK
Content-Type: audio/mpeg
Transfer-Encoding: chunked

[binary MP3 stream]
```

**Key Difference:** v3 may use chunked encoding; same binary format.

---

## 4. Authentication

### v1
```
Authorization: Bearer <IAM_TOKEN>
// or
YANDEX-API-KEY: <API_KEY>
```

### v3
```
Authorization: Bearer <IAM_TOKEN>
x-client-request-id: <UUID>  (recommended, for tracing)
```

**Both use IAM token** (if service account), or `YANDEX-API-KEY`.

---

## 5. Voice Support Comparison

### Voices Available in Both v1 & v3

| Voice | RU | EN | v1 Roles | v3 Roles | Notes |
|-------|----|----|----------|----------|-------|
| alena | ✅ | ✅ | — | friendly, official | Premium, female |
| filipp | ✅ | ✅ | — | official | Premium, male |
| ermil | ✅ | — | — | friendly, official | Premium, male |
| jane | ✅ | ✅ | — | — | Standard |
| omazh | ✅ | ✅ | — | friendly | Standard, female |
| zahar | ✅ | — | — | friendly, official | Standard, male |

**Key:** v3 supports `role` for premium voices; v1 often returns 400 error when `role` is sent.

---

## 6. Feature Comparison

### Supported Formats

| Feature | v1 | v3 | Notes |
|---------|----|----|-------|
| `.mp3` | ✅ | ✅ | |
| `.ogg` / OggOpus | ✅ | ✅ | |
| `.wav` | ❌ | ❌ | Not supported by Yandex |
| Linear PCM (raw) | — | ✅ | Container-less raw audio |
| Sample Rates | 22050, 48000 Hz | 22050, 48000 Hz | |

### Language Support

| Language | v1 | v3 | Notes |
|----------|----|----|-------|
| Russian (ru-RU) | ✅ | ✅ | Primary language, all premium voices |
| English (en-US) | ✅ | ✅ | Via alena, filipp, jane, omazh |
| Bilingual (auto-detect) | ✅ via Magnolia | ✅ | Mixed text per sentence |

### Advanced Features

| Feature | v1 | v3 | Magnolia Impact |
|---------|----|----|-----------------|
| SSML Support | ✅ | ✅ | Enables pause control in Reader Mode |
| Role/Style Control | ❌ (400 errors) | ✅ | Enables emotional variations without re-recording |
| Pitch Shift | ❌ | ✅ | Optional: tone control for Reader Mode |
| Volume Control | ❌ | ✅ | Optional: dynamic loudness |
| Phoneme Alignment | ❌ | ❌ | Not provided by Yandex (limitation for Reader Mode) |
| Duration Metadata | ❌ | ❌ | Need separate estimation |

---

## 7. Error Handling

### Common v1 Errors

| Code | Meaning | Solution |
|------|---------|----------|
| 400 | Bad request (invalid role for voice) | Remove role for non-premium voices |
| 401/403 | Auth failed (bad token/key) | Refresh IAM token or check API key |
| 413 | Text too long (> 5000 chars) | Split into segments |
| 429 | Rate limit | Implement backoff (10 req/min in Magnolia) |

### v3 May Add

- `INVALID_ARGUMENT` for unsupported `hints` combinations
- `UNAVAILABLE` if API temporarily down
- Same 400/401/413/429 as v1

---

## 8. Implementation Strategy (Sprint 1.2 Outcome)

### Phase 1: v3 Client Isolation (No Breaking Changes)
1. Create `app/yandex_v3_client.py` — standalone from v1
2. Methods:
   - `_build_v3_hints(voice, speed, role, pitch_shift, volume) → list`
   - `_build_v3_audio_spec(format, sample_rate) → dict`
   - `synthesize_v3(text, voice, language, ...) → bytes` — returns audio

3. Add feature flag: `USE_V3_API=false` in `app/config.py`
4. Endpoint route: `/api/synthesize-v3` (test only, not default)

### Phase 2: Quality Comparison (No Code Changes Yet)
1. Run v3 on baseline texts
2. Measure: naturalness, role variation, mixed-mode compatibility
3. Go/No-go decision based on quality

### Phase 3: Default Switch (If Quality OK)
1. Update `/api/synthesize` to default to v3
2. Fallback to v1 if v3 fails
3. Monitor error rates

---

## 9. Key Uncertainties to Resolve (Roadblocks)

1. **Phoneme Alignment:** Does v3 provide word timestamps? → Needed for Reader Mode sync
2. **Billing:** Are v3 requests cheaper/same/more expensive than v1?
3. **Voice Deprecation:** Will alena/filipp be removed from v1? When?
4. **Mixed-Language Edge Cases:** How does v3 handle short EN phrases in RU text?
5. **SSML Support:** Does v3 parse `<break>` tags? Same format as v1?

→ **Action:** Check Yandex docs or contact support in Sprint 2 if blocking.

---

## 10. Files to Create/Modify

### New Files
- `app/yandex_v3_client.py` — v3-specific logic
- `tests/test_yandex_v3_client.py` — v3 unit tests

### Existing Files (Modifications)
- `app/config.py` — add `USE_V3_API` flag
- `.gitignore` — ensure no API keys

### Documentation Only (No Code)
- `docs/V3_API_FORMAT.md` ← You are here
- `docs/READER_MODE_V3_COMPAT.md` ← Sprint 2

---

## 11. References

1. Yandex Cloud TTS Documentation:
   - https://yandex.cloud/docs/speechkit/tts-v3/
   - https://yandex.cloud/docs/speechkit/tts/

2. Magnolia TTS Codebase:
   - [app/yandex_client.py](../app/yandex_client.py) — v1 implementation
   - [YANDEX_V3_MIGRATION_PLAN.md](../YANDEX_V3_MIGRATION_PLAN.md) — Technical notes
   - [app/config.py](../app/config.py) — Configuration

3. Sprint 1 Context:
   - [SPRINT_ROADMAP_3W.md](./SPRINT_ROADMAP_3W.md) — Full 3-week plan
   - [V3_MIGRATION_CHECKLIST.md](./V3_MIGRATION_CHECKLIST.md) — Execution checklist

---

**Status:** Ready for implementation  
**Next Step (Sprint 1.3):** Voice shortlist selection  
**Blocker:** None identified  
**Review:** Complete when baseline audio + v3_format docs both ready

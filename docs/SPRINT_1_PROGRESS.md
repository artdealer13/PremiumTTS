# Sprint 1 — Progress Report  
*Magnolia TTS v3 Migration — Baseline & Foundation*

---

## ✅ Task 1.1: Baseline Capture — COMPLETE

**Status:** 🟢 DONE  
**Duration:** ~25 minutes (including rate limit delays)

**Output:**
- ✅ Control texts matrix: 12 texts (4 RU, 3 EN, 2 mixed, 3 other)
- ✅ All synthesized: 24 audio files (12 texts × 2 voices: alena, filipp)
- ✅ Manifest: `tests/data/v1_baseline/baseline_manifest.json` (24 records)
- ✅ Total audio: ~36 KB (MP3 format, 48kHz)

**Baseline Details:**
```
RU texts:       4 (neutral, formal, technical, poetic)
EN texts:       3 (neutral, formal, pangram)
Mixed texts:    2 (RU-EN balanced, technical)
Voices tested:  alena, filipp
Speed:          1.0 (default)
Emotion:        neutral
Format:         MP3
```

**Quality Notes:**
- All syntheses successful
- Files stored with content hash for integrity verification
- Metadata captured: timestamp, file size, hash, parameters
- Ready for v3 quality comparison

---

## 🔄 Task 1.2: V3 API Format Study — IN PROGRESS

**Next Steps:**
1. Read Yandex SpeechKit v3 documentation
2. Map v1 parameters → v3 fields (speed, emotion, role, etc.)
3. Check SSML support
4. Verify authentication method
5. Document mapping in `docs/V3_API_FORMAT.md`

**Starting Point:**
- Service account loaded: `service_account_key.json` ✅
- IAM auth method configured ✅
- v1 API working (validate endpoint: `/synthesize_v2`)

---

## 📋 Task 1.3: Voice Shortlist Selection — PENDING

**Depends on:** 1.2 (need v3 voice list)

**Criteria:**
- RU voices: 2-3 (from alena, filipp, ermil family)
- EN voices: 1-2 (from john, amira family)
- Mixed-mode compatible

---

## 🔧 Task 1.4: CI/CD Support — PENDING

**Actions:**
- Update `.gitattributes` for audio LFS (if needed)
- Verify `scripts/safe_check.sh` still passes
- Create branch `sprint/v3-migration`

---

## 📊 Summary Stats

| Metric | Value |
|--------|-------|
| Baseline files | 24 MP3s |
| Total baseline size | ~36 KB |
| Control text count | 12 |
| Voice variants | 2 |
| Success rate | 100% (24/24) |
| Rate limit impact | Resolved with 7s delays |

---

**Next Meeting:** After 1.2 (V3 API mapping complete), review with user for 1.3 voice shortlist selection.

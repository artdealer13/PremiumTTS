"""
Application Constants - Single Source of Truth

This module defines all application-wide constants including:
- Text processing limits
- Audio format specifications
- Synthesis batch configuration
- Voice and language constraints

All validation logic should reference these constants to ensure consistency.
"""

from enum import Enum
from typing import Iterable, List, Optional, Union

# ============================================================================
# TEXT PROCESSING LIMITS
# ============================================================================

# Maximum text length in characters (Yandex SpeechKit has ~5000 char limit per request)
# We split longer texts into segments automatically
TEXT_MAX_LENGTH = 50_000  # 50K chars ≈ 8-10 pages of text

# Maximum number of language-switch segments in mixed-language mode
# Too many switches can degrade synthesis quality and increase processing time
SEGMENT_LIMIT_MIXED = 100  # Practical limit for smooth processing


# ============================================================================
# AUDIO FORMAT SPECIFICATIONS
# ============================================================================

# Supported audio formats (Yandex SpeechKit compatible)
# - mp3: Most compatible, ~128kbps encoding
# - oggopus: Best quality/size ratio, modern codec
# - lpcm: Uncompressed WAV, highest quality but largest files
VALID_FORMATS = ("mp3", "oggopus", "lpcm")

# Supported sample rates in Hz
# - 48000: Studio quality (recommended for music/premium content)
# - 16000: Telephony quality (sufficient for voice)
# - 8000: Low bandwidth (minimal quality)
VALID_SAMPLE_RATES = ("48000", "16000", "8000")


# ============================================================================
# SYNTHESIS PERFORMANCE
# ============================================================================

# Batch size for parallel synthesis requests
# Larger batches = faster but more memory usage
# Smaller batches = slower but more stable
# Current value balances speed and reliability
SYNTHESIS_BATCH_SIZE = 5  # Process 5 segments concurrently


# ============================================================================
# AUDIO COMBINATION PARAMETERS
# ============================================================================

# Pause duration between audio segments (milliseconds)
# Longer pauses for better pacing in long texts, shorter for quick responses
AUDIO_PAUSE_LONG_MS = 100  # For texts with >10 segments
AUDIO_PAUSE_SHORT_MS = 50  # For texts with ≤10 segments
AUDIO_PAUSE_THRESHOLD = 10  # Segment count threshold for pause selection


# ============================================================================
# TTS REASON CODES
# ============================================================================


class TTSReasonCode(str, Enum):
    """Unified reason codes for fallback policy, degradation and user-visible errors."""

    ROLE_REJECT = "ROLE_REJECT"
    EMPTY_UTTERANCE = "EMPTY_UTTERANCE"
    TEXT_TOO_LONG = "TEXT_TOO_LONG"
    EMOTION_UNSUPPORTED = "EMOTION_UNSUPPORTED"
    VOICE_REJECTED = "VOICE_REJECTED"
    V3_UNAVAILABLE = "V3_UNAVAILABLE"
    TRANSPORT_RETRY_EXHAUSTED = "TRANSPORT_RETRY_EXHAUSTED"
    FALLBACK_POLICY_BLOCKED = "FALLBACK_POLICY_BLOCKED"


TTS_QUALITY_REASON_CODES = frozenset(
    {
        TTSReasonCode.ROLE_REJECT,
        TTSReasonCode.EMPTY_UTTERANCE,
        TTSReasonCode.TEXT_TOO_LONG,
        TTSReasonCode.EMOTION_UNSUPPORTED,
        TTSReasonCode.VOICE_REJECTED,
    }
)

TTS_AVAILABILITY_REASON_CODES = frozenset(
    {
        TTSReasonCode.V3_UNAVAILABLE,
        TTSReasonCode.TRANSPORT_RETRY_EXHAUSTED,
    }
)

TTS_ALL_FALLBACK_REASON_CODES = TTS_QUALITY_REASON_CODES | TTS_AVAILABILITY_REASON_CODES


TTS_DEGRADATION_REASON_HINTS = {
    TTSReasonCode.EMPTY_UTTERANCE: "упрощена SSML-разметка",
    TTSReasonCode.TEXT_TOO_LONG: "сокращён риск ошибки на длинном тексте",
    TTSReasonCode.ROLE_REJECT: "применена совместимая роль голоса",
    TTSReasonCode.EMOTION_UNSUPPORTED: "эмоция переключена на поддерживаемую",
    TTSReasonCode.VOICE_REJECTED: "выбран совместимый голос",
    TTSReasonCode.V3_UNAVAILABLE: "использован стабильный API-режим",
    TTSReasonCode.TRANSPORT_RETRY_EXHAUSTED: "повторные попытки соединения исчерпаны",
}


ReasonCodeLike = Union[TTSReasonCode, str]


def parse_tts_reason_code(raw_code: ReasonCodeLike) -> Optional[TTSReasonCode]:
    if isinstance(raw_code, TTSReasonCode):
        return raw_code
    normalized = str(raw_code or "").strip().upper()
    if not normalized:
        return None
    for code in TTSReasonCode:
        if code.value == normalized:
            return code
    return None


def serialize_tts_reason_codes(reason_codes: Iterable[ReasonCodeLike]) -> str:
    unique: List[str] = []
    seen = set()
    for raw in reason_codes:
        code = parse_tts_reason_code(raw)
        if not code:
            continue
        if code.value in seen:
            continue
        seen.add(code.value)
        unique.append(code.value)
    return ",".join(unique)


def parse_tts_reason_codes_csv(reason_codes_csv: str) -> List[TTSReasonCode]:
    parsed: List[TTSReasonCode] = []
    for token in [part.strip() for part in str(reason_codes_csv or "").split(",") if part.strip()]:
        code = parse_tts_reason_code(token)
        if code and code not in parsed:
            parsed.append(code)
    return parsed


def build_tts_degradation_message(reason_codes_csv: str) -> str:
    reason_codes = parse_tts_reason_codes_csv(reason_codes_csv)
    if not reason_codes:
        return ""

    hints: List[str] = []
    for reason_code in reason_codes:
        hint = TTS_DEGRADATION_REASON_HINTS.get(reason_code)
        if hint and hint not in hints:
            hints.append(hint)

    if not hints:
        return "Аудио создано с безопасной адаптацией параметров синтеза."

    return "Аудио создано с безопасной адаптацией синтеза: " + "; ".join(hints) + "."

from enum import Enum


class TTSReasonCode(Enum):
    ROLE_REJECT = "ROLE_REJECT"
    EMPTY_UTTERANCE = "EMPTY_UTTERANCE"
    V3_UNAVAILABLE = "V3_UNAVAILABLE"
    TEXT_TOO_LONG = "TEXT_TOO_LONG"
    EMOTION_UNSUPPORTED = "EMOTION_UNSUPPORTED"
    VOICE_REJECTED = "VOICE_REJECTED"
    FALLBACK_POLICY_BLOCKED = "FALLBACK_POLICY_BLOCKED"
    TRANSPORT_RETRY_EXHAUSTED = "TRANSPORT_RETRY_EXHAUSTED"


TTS_ALL_FALLBACK_REASON_CODES = {
    TTSReasonCode.ROLE_REJECT,
    TTSReasonCode.EMPTY_UTTERANCE,
    TTSReasonCode.V3_UNAVAILABLE,
    TTSReasonCode.TEXT_TOO_LONG,
    TTSReasonCode.EMOTION_UNSUPPORTED,
    TTSReasonCode.VOICE_REJECTED,
    TTSReasonCode.FALLBACK_POLICY_BLOCKED,
    TTSReasonCode.TRANSPORT_RETRY_EXHAUSTED,
}

TTS_AVAILABILITY_REASON_CODES = {
    TTSReasonCode.V3_UNAVAILABLE,
    TTSReasonCode.TRANSPORT_RETRY_EXHAUSTED,
}

TTS_QUALITY_REASON_CODES = {
    TTSReasonCode.ROLE_REJECT,
    TTSReasonCode.EMPTY_UTTERANCE,
    TTSReasonCode.TEXT_TOO_LONG,
    TTSReasonCode.EMOTION_UNSUPPORTED,
    TTSReasonCode.VOICE_REJECTED,
}

VOICE_ROLE_CAPABILITIES = {
    "lera":      {"neutral", "friendly"},
    "alexander": {"neutral", "good"},
}


def parse_tts_reason_code(value: object) -> TTSReasonCode:
    raw = str(value or "").strip().upper()
    try:
        return TTSReasonCode[raw]
    except KeyError:
        return TTSReasonCode.FALLBACK_POLICY_BLOCKED

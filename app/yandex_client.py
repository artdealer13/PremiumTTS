"""Yandex SpeechKit API client - FULLY ASYNC with httpx"""

import asyncio
import html
import os
import random
import re
import time
import uuid
import jwt
from typing import Dict, Any, Optional, Tuple
import httpx

from loguru import logger
from tenacity import (
    AsyncRetrying,
    stop_after_attempt,
    wait_exponential,
    wait_random,
    retry_if_exception,
    retry_if_exception_type,
    before_sleep_log,
)

from .exceptions import (
    YandexAuthError,
    YandexNoKeyError,
    YandexRateLimitError,
    YandexQuotaExceededError,
    YandexServerError,
    YandexAPIError,
    YandexTimeoutError,
)
from .constants import (
    TTSReasonCode,
    TTS_ALL_FALLBACK_REASON_CODES,
    TTS_AVAILABILITY_REASON_CODES,
    TTS_QUALITY_REASON_CODES,
    parse_tts_reason_code,
)
from .settings import settings
from .voice_roles import VOICE_ROLE_CAPABILITIES

NO_KEY_MESSAGE = (
    "Нет ключа Yandex. Добавьте service_account_key.json в папку проекта. "
    "Инструкция: YANDEX_KEY_PROMPT.md (скопируй промпт в Yandex GPT / ChatGPT)."
)


class _SimpleCircuitBreaker:
    """Minimal in-process circuit breaker for Yandex API calls."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout_seconds: int = 120):
        self._failure_threshold = max(1, int(failure_threshold))
        self._recovery_timeout_seconds = max(1, int(recovery_timeout_seconds))
        self._failure_count = 0
        self._opened_at_monotonic = 0.0
        self._probe_mode = False

    def allow_request(self) -> bool:
        if self._failure_count < self._failure_threshold:
            return True
        # Half-open after timeout expires.
        if (time.monotonic() - self._opened_at_monotonic) >= self._recovery_timeout_seconds:
            if not self._probe_mode:
                logger.info(
                    "Circuit breaker entering probe mode after {}s cooldown",
                    self._recovery_timeout_seconds,
                )
                self._probe_mode = True
            return True
        return False

    def record_success(self) -> None:
        was_open = self._failure_count >= self._failure_threshold or self._opened_at_monotonic > 0.0
        self._failure_count = 0
        self._opened_at_monotonic = 0.0
        self._probe_mode = False
        if was_open:
            logger.info("Circuit breaker closed after successful probe request")

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self._failure_threshold and self._opened_at_monotonic <= 0.0:
            self._opened_at_monotonic = time.monotonic()
            self._probe_mode = False
            logger.error(
                "Circuit breaker opened after {} consecutive failures; recovery timeout={}s",
                self._failure_count,
                self._recovery_timeout_seconds,
            )
            return

        if self._opened_at_monotonic > 0.0 and self._probe_mode:
            self._opened_at_monotonic = time.monotonic()
            self._probe_mode = False
            logger.warning(
                "Circuit breaker probe failed; extending cooldown by {}s",
                self._recovery_timeout_seconds,
            )


class NoKeyYandexClient:
    """Заглушка когда ключа нет — приложение запускается, синтез возвращает понятную ошибку."""

    service_account = {}

    async def get_iam_token(self) -> str:
        raise YandexNoKeyError()

    async def synthesize(self, *args, **kwargs) -> bytes:
        raise YandexNoKeyError()

    async def synthesize_with_retry(self, *args, **kwargs) -> bytes:
        raise YandexNoKeyError()

    async def synthesize_robust(self, *args, **kwargs) -> bytes:
        raise YandexNoKeyError()

    async def close(self) -> None:
        pass

    async def __aenter__(self) -> "NoKeyYandexClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()


class YandexRetryPolicy:
    """Transport retry policy for Yandex TTS segment synthesis."""

    _TRANSPORT_ERROR_MARKERS = (
        "incomplete chunked read",
        "peer closed connection",
    )

    def __init__(
        self,
        *,
        max_attempts: int = 3,
        base_backoff_seconds: float = 0.4,
        jitter_max_ms: int = 500,
        rate_limit_backoff_seconds: float = 1.5,
    ):
        self.max_attempts = max(1, max_attempts)
        self.base_backoff_seconds = max(0.0, base_backoff_seconds)
        self.jitter_max_ms = max(0, jitter_max_ms)
        self.rate_limit_backoff_seconds = max(0.0, rate_limit_backoff_seconds)

    def is_retryable_exception(self, exc: BaseException) -> bool:
        if isinstance(
            exc,
            (
                httpx.RequestError,
                httpx.ReadTimeout,
                httpx.ConnectTimeout,
                httpx.ReadError,
                httpx.TimeoutException,
                YandexTimeoutError,
                YandexServerError,
                YandexRateLimitError,
            ),
        ):
            return True

        error_text = str(exc).lower()
        return any(marker in error_text for marker in self._TRANSPORT_ERROR_MARKERS)

    def compute_backoff_seconds(self, retry_state) -> float:
        exponent = max(0, retry_state.attempt_number - 1)
        base = self.base_backoff_seconds * (2**exponent)
        outcome = getattr(retry_state, "outcome", None)
        exc = outcome.exception() if outcome else None
        if isinstance(exc, YandexRateLimitError):
            base = max(base, self.rate_limit_backoff_seconds * (2**exponent))
        jitter = random.uniform(0.0, self.jitter_max_ms / 1000.0)
        return base + jitter

    def log_retry_warning(self, retry_state, request_id: str, session_id: str) -> None:
        exc = retry_state.outcome.exception() if retry_state.outcome else None
        reason = str(exc)[:260] if exc else "unknown transport error"
        logger.warning(
            "[TTS:{}|sess:{}] retry attempt {}/{}: {}",
            request_id,
            session_id,
            retry_state.attempt_number,
            self.max_attempts,
            reason,
        )

    def build_retryer(self, request_id: str, session_id: str) -> AsyncRetrying:
        return AsyncRetrying(
            stop=stop_after_attempt(self.max_attempts),
            wait=self.compute_backoff_seconds,
            retry=retry_if_exception(self.is_retryable_exception),
            before_sleep=lambda rs: self.log_retry_warning(rs, request_id, session_id),
            reraise=True,
        )


class AdvancedSSMLBuilder:
    """Build expressive SSML for narrative/dialog synthesis modes."""

    _ALLOWED_INTENSITIES = {"soft", "medium", "max"}

    _DEFAULT_KEYWORDS = {
        "важно",
        "внимание",
        "срочно",
        "главное",
        "критично",
        "important",
        "warning",
        "urgent",
        "must",
    }

    _EMOTIONAL_WORDS = {
        "невероятно",
        "ослепительно",
        "восхитительно",
        "мощно",
        "ярко",
        "эмоционально",
        "intense",
        "amazing",
        "incredible",
    }

    _BREATHING_CUES = (
        "но",
        "однако",
        "и вдруг",
        "поэтому",
        "между тем",
        "а затем",
        "кстати",
    )

    _MODE_PROSODY = {
        "narrative": {
            "rate": "97%",
            "pitch": "+2st",
            "contour": "(0%,+0st) (35%,+2st) (70%,+1st) (100%,-2st)",
            "comma_break": "170ms",
            "terminal_break": "390ms",
            "paragraph_break": "700ms",
        },
        "dialog": {
            "rate": "106%",
            "pitch": "+4st",
            "contour": "(0%,+0st) (45%,+3st) (78%,+4st) (100%,+2st)",
            "comma_break": "130ms",
            "terminal_break": "280ms",
            "paragraph_break": "520ms",
        },
    }

    _MIXED_MODE_PROSODY = {
        "narrative": {
            "rate": "99%",
            "pitch": "+3st",
            "contour": "(0%,+0st) (40%,+3st) (75%,+2st) (100%,-1st)",
            "comma_break": "155ms",
            "terminal_break": "360ms",
            "paragraph_break": "640ms",
        },
        "dialog": {
            "rate": "109%",
            "pitch": "+5st",
            "contour": "(0%,+0st) (45%,+4st) (78%,+5st) (100%,+3st)",
            "comma_break": "120ms",
            "terminal_break": "260ms",
            "paragraph_break": "470ms",
        },
    }

    _QUESTION_CONTOUR = "(0%,+0st) (60%,+2st) (100%,+4st)"
    _EXCLAMATORY_CONTOUR = "(0%,+1st) (45%,+4st) (82%,+6st) (100%,+2st)"

    def __init__(self, keywords: Optional[set[str]] = None, intensity: str = "medium"):
        self._keywords = set(keywords or self._DEFAULT_KEYWORDS)
        self._intensity = self._resolve_intensity(intensity)

    @classmethod
    def _resolve_intensity(cls, intensity: Optional[str]) -> str:
        value = (intensity or "medium").strip().lower()
        return value if value in cls._ALLOWED_INTENSITIES else "medium"

    @staticmethod
    def _apply_percent_delta(value: str, delta: int) -> str:
        base = int(str(value).replace("%", ""))
        return f"{base + delta}%"

    @staticmethod
    def _apply_semitone_delta(value: str, delta: int) -> str:
        raw = str(value).replace("st", "")
        base = int(raw)
        sign = "+" if base + delta >= 0 else ""
        return f"{sign}{base + delta}st"

    @staticmethod
    def _apply_ms_delta(value: str, delta: int) -> str:
        base = int(str(value).replace("ms", ""))
        return f"{max(80, base + delta)}ms"

    @staticmethod
    def _infer_text_type(text: str, mode: str) -> str:
        source = (text or "").strip()
        lowered = source.lower()
        question_count = source.count("?")
        exclamation_count = source.count("!")
        dialog_markers = source.count("—") + source.count("«") + source.count("»")

        if question_count >= 1:
            return "question"
        if exclamation_count >= 2 or any(
            word in lowered for word in ("невероят", "срочно", "amazing")
        ):
            return "emotional"
        if dialog_markers > 0 and mode == "dialog":
            return "dialog"
        if any(token in lowered for token in ("новость", "сообщает", "breaking", "report")):
            return "news"
        return "narrative"

    @staticmethod
    def _tune_profile(profile: Dict[str, str], text_type: str) -> Dict[str, str]:
        tuned = dict(profile)
        if text_type == "question":
            tuned["rate"] = "110%"
            tuned["pitch"] = "+5st"
            tuned["terminal_break"] = "240ms"
        elif text_type == "emotional":
            tuned["rate"] = "112%"
            tuned["pitch"] = "+6st"
            tuned["terminal_break"] = "230ms"
        elif text_type == "news":
            tuned["rate"] = "101%"
            tuned["pitch"] = "+3st"
            tuned["contour"] = "(0%,+0st) (40%,+2st) (75%,+3st) (100%,+1st)"
        return tuned

    def _apply_intensity_to_profile(
        self, profile: Dict[str, str], intensity: str
    ) -> Dict[str, str]:
        tuned = dict(profile)
        if intensity == "soft":
            tuned["rate"] = self._apply_percent_delta(tuned["rate"], -6)
            tuned["pitch"] = self._apply_semitone_delta(tuned["pitch"], -2)
            tuned["comma_break"] = self._apply_ms_delta(tuned["comma_break"], 40)
            tuned["terminal_break"] = self._apply_ms_delta(tuned["terminal_break"], 80)
            tuned["paragraph_break"] = self._apply_ms_delta(tuned["paragraph_break"], 120)
        elif intensity == "max":
            tuned["rate"] = self._apply_percent_delta(tuned["rate"], 4)
            tuned["pitch"] = self._apply_semitone_delta(tuned["pitch"], 2)
            tuned["comma_break"] = self._apply_ms_delta(tuned["comma_break"], -25)
            tuned["terminal_break"] = self._apply_ms_delta(tuned["terminal_break"], -45)
            tuned["paragraph_break"] = self._apply_ms_delta(tuned["paragraph_break"], -70)
        return tuned

    @staticmethod
    def _inject_breathing_pauses(text: str, *, intensity: str) -> str:
        if intensity == "soft":
            return text
        breath_ms = "220ms" if intensity == "medium" else "280ms"
        out = text
        for cue in AdvancedSSMLBuilder._BREATHING_CUES:
            out = re.sub(
                rf"([.!?]\s+)({re.escape(cue)}\b)",
                rf'\1<break time="{breath_ms}"/> \2',
                out,
                flags=re.IGNORECASE,
            )
        return out

    @staticmethod
    def _emphasize_names(text: str) -> str:
        return re.sub(
            r"(?<![\w>])([A-ZА-ЯЁ][a-zа-яё]{2,})(?![\w<])",
            r'<emphasis level="moderate">\1</emphasis>',
            text,
        )

    @staticmethod
    def _is_ssml_document(text: str) -> bool:
        return bool(
            re.match(r"^\s*<speak[\s>].*</speak>\s*$", text, flags=re.IGNORECASE | re.DOTALL)
        )

    @staticmethod
    def _has_mixed_scripts(text: str) -> bool:
        source = text or ""
        return bool(re.search(r"[A-Za-z]", source) and re.search(r"[А-Яа-яЁё]", source))

    def _apply_emphasis(self, text: str, *, intensity: str) -> str:
        emphasized = text
        level = "moderate" if intensity == "soft" else "strong"
        for keyword in sorted(self._keywords | self._EMOTIONAL_WORDS, key=len, reverse=True):
            pattern = re.compile(rf"(?<![\w-])({re.escape(keyword)})(?![\w-])", flags=re.IGNORECASE)
            emphasized = pattern.sub(rf'<emphasis level="{level}">\1</emphasis>', emphasized)
        emphasized = self._emphasize_names(emphasized)
        return emphasized

    @staticmethod
    def _inject_breaks(text: str, *, comma_break: str, terminal_break: str) -> str:
        # Smart pause insertion keeps punctuation in-place and adds pauses only when needed.
        out = re.sub(r"([,;:])\s+", rf'\1 <break time="{comma_break}"/> ', text)
        out = re.sub(r"([.!?])\s+", rf'\1 <break time="{terminal_break}"/> ', out)
        return out

    def build(self, text: str, mode: str = "narrative", intensity: Optional[str] = None) -> str:
        source = (text or "").strip()
        if self._is_ssml_document(source):
            return source

        intensity_key = self._resolve_intensity(intensity or self._intensity)

        mode_key = mode if mode in self._MODE_PROSODY else "narrative"
        profile = (
            self._MIXED_MODE_PROSODY[mode_key]
            if self._has_mixed_scripts(source)
            else self._MODE_PROSODY[mode_key]
        )
        profile = self._tune_profile(profile, self._infer_text_type(source, mode_key))
        profile = self._apply_intensity_to_profile(profile, intensity_key)

        escaped = html.escape(source)
        paragraphs = [chunk.strip() for chunk in re.split(r"\n\s*\n", escaped) if chunk.strip()]
        if not paragraphs:
            paragraphs = [""]

        paragraph_ssml: list[str] = []
        for paragraph in paragraphs:
            paragraph_text = self._apply_emphasis(paragraph, intensity=intensity_key)
            paragraph_text = self._inject_breathing_pauses(paragraph_text, intensity=intensity_key)
            paragraph_text = self._inject_breaks(
                paragraph_text,
                comma_break=profile["comma_break"],
                terminal_break=profile["terminal_break"],
            )
            contour = (
                (
                    "(0%,+0st) (60%,+1st) (100%,+2st)"
                    if intensity_key == "soft"
                    else (
                        "(0%,+0st) (60%,+2st) (100%,+4st)"
                        if intensity_key == "medium"
                        else "(0%,+1st) (55%,+4st) (100%,+7st)"
                    )
                )
                if "?" in paragraph_text and mode_key == "dialog"
                else (
                    (
                        "(0%,+0st) (45%,+2st) (100%,+1st)"
                        if intensity_key == "soft"
                        else (
                            self._EXCLAMATORY_CONTOUR
                            if intensity_key == "medium"
                            else "(0%,+1st) (45%,+5st) (82%,+7st) (100%,+3st)"
                        )
                    )
                    if "!" in paragraph_text
                    else profile["contour"]
                )
            )
            paragraph_ssml.append(
                (
                    f'<p><prosody rate="{profile["rate"]}" '
                    f'pitch="{profile["pitch"]}" contour="{contour}">{paragraph_text}'
                    f"</prosody></p>"
                )
            )

        joiner = f' <break time="{profile["paragraph_break"]}"/> '
        return f"<speak>{joiner.join(paragraph_ssml)}</speak>"


def infer_adaptive_segment_mode(text: str) -> str:
    source = (text or "").strip()
    if not source:
        return "narrative"

    question_marks = source.count("?")
    exclamation_marks = source.count("!")
    dialog_markers = source.count("—") + source.count('"') + source.count("«") + source.count("»")
    if question_marks > 0 or exclamation_marks > 0 or dialog_markers > 0:
        return "dialog"
    if len(source) <= 120 and source.count(",") + source.count(";") + source.count(":") >= 2:
        return "dialog"
    return "narrative"


def _has_mixed_scripts(text: str) -> bool:
    source = text or ""
    return bool(re.search(r"[A-Za-z]", source) and re.search(r"[А-Яа-яЁё]", source))


def _count_punctuation_signals(text: str) -> int:
    source = text or ""
    return sum(source.count(marker) for marker in (",", ";", ":", ".", "?", "!", "—"))


def resolve_adaptive_segment_speed(
    *,
    text: str,
    base_speed: str,
    mode: Optional[str] = None,
) -> str:
    source = (text or "").strip()
    resolved_mode = mode or infer_adaptive_segment_mode(source)

    try:
        base_value = float(base_speed)
    except (TypeError, ValueError):
        base_value = 1.0

    text_length = len(source)
    punctuation = _count_punctuation_signals(source)
    mixed_boost = 0.01 if _has_mixed_scripts(source) else 0.0

    if resolved_mode == "dialog":
        if text_length <= 45:
            multiplier = 1.10
        elif text_length <= 90:
            multiplier = 1.08
        elif text_length <= 160:
            multiplier = 1.05
        else:
            multiplier = 1.02
        if punctuation >= 4:
            multiplier += 0.01
        multiplier += mixed_boost
        multiplier = min(1.10, multiplier)
    else:
        if text_length <= 90:
            multiplier = 0.97
        elif text_length <= 180:
            multiplier = 0.95
        elif text_length <= 320:
            multiplier = 0.93
        else:
            multiplier = 0.92
        if punctuation >= 4:
            multiplier -= 0.01
        multiplier += mixed_boost / 2
        multiplier = max(0.92, multiplier)

    resolved = max(0.1, min(3.0, base_value * multiplier))
    return f"{resolved:.2f}"


def resolve_adaptive_segment_pitch_shift(
    *,
    text: str,
    base_pitch_shift: int,
    role: str = "",
    mode: Optional[str] = None,
) -> int:
    source = (text or "").strip()
    resolved_mode = mode or infer_adaptive_segment_mode(source)
    role_key = (role or "").strip().lower()

    if role_key in {"cheerful", "friendly"}:
        delta = 10 if resolved_mode == "dialog" else 6
    elif role_key == "good":
        delta = 7 if resolved_mode == "dialog" else 4
    elif role_key == "strict":
        delta = -3 if resolved_mode == "dialog" else -5
    elif role_key == "whisper":
        delta = -4 if resolved_mode == "dialog" else -6
    else:
        delta = 3 if resolved_mode == "dialog" else 0

    if "?" in source or "!" in source:
        delta += 2 if resolved_mode == "dialog" else 1
    if _has_mixed_scripts(source):
        delta += 2
    if len(source) > 200 and resolved_mode == "narrative":
        delta -= 2

    resolved = int(base_pitch_shift) + delta
    return max(-1000, min(1000, resolved))


def resolve_adaptive_segment_params(
    *,
    text: str,
    base_speed: str,
    base_pitch_shift: int,
    role: str = "",
    mode: Optional[str] = None,
) -> Tuple[str, int, str]:
    resolved_mode = mode or infer_adaptive_segment_mode(text)
    speed = resolve_adaptive_segment_speed(text=text, base_speed=base_speed, mode=resolved_mode)
    pitch_shift = resolve_adaptive_segment_pitch_shift(
        text=text,
        base_pitch_shift=base_pitch_shift,
        role=role,
        mode=resolved_mode,
    )
    return speed, pitch_shift, resolved_mode


class YandexClient:
    """Client for Yandex SpeechKit TTS API - Fully async"""

    IAM_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
    TTS_URL = "https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize"
    TTS_URL_V3 = "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"

    _ALLOWED_API_KEY_AUTH_TYPES = {"Bearer", "Api-Key"}
    _EMOTION_UNSUPPORTED_MARKERS = (
        "unsupported emotion",
        "emotion is requested",
        "эмоц",
        "амплуа",
        "style",
        "role",
    )
    _ROLE_UNSUPPORTED_MARKERS = (
        "unsupported role",
        "unsupported style",
        "role is requested",
        "style is requested",
        "амплуа",
        "style",
        "role",
    )
    _V1_EMOTION_SUPPORTED_VOICES = {"jane", "omazh"}
    _V1_SAFE_VOICE_BY_LANGUAGE = {
        "ru-RU": "marina",
        "en-US": "john",
    }
    _LEGACY_VOICE_ALIASES = {
        "ru-RU": {
            "oksana": "marina",
            "alyss": "marina",
            "ermil": "alexander",
            "zahar": "alexander",
            "filipp": "alexander",
        },
    }
    _VOICE_ROLE_CAPABILITIES = VOICE_ROLE_CAPABILITIES
    _VOICE_ROLE_PROFILES = {
        "marina": ("friendly", "neutral", "whisper"),
        "dasha": ("cheerful", "friendly", "neutral"),
        "kirill": ("cheerful", "strict", "neutral"),
        "alexander": ("cheerful", "neutral"),
        "alena": ("good", "neutral"),
        "zamira_ru": ("cheerful", "friendly", "oratory", "neutral"),
        "yulduz_ru": ("cheerful", "friendly", "oratory", "neutral"),
        "saule_ru": ("friendly", "cheerful", "oratory", "neutral"),
        "filipp": ("oratory", "friendly", "cheerful", "neutral"),
        "ermil": ("oratory", "friendly", "cheerful", "neutral"),
        "zahar": ("oratory", "friendly", "cheerful", "neutral"),
    }
    _VOICE_ULTRA_PROFILES = {
        "default": {
            "dialog": {
                "speed_mult": 1.07,
                "pitch_delta": 45,
                "roles": ("cheerful", "friendly", "neutral"),
            },
            "narrative": {
                "speed_mult": 0.99,
                "pitch_delta": 18,
                "roles": ("friendly", "neutral"),
            },
        },
        "dasha": {
            "dialog": {
                "speed_mult": 1.13,
                "pitch_delta": 96,
                "roles": ("cheerful", "friendly", "neutral"),
            },
            "narrative": {
                "speed_mult": 1.01,
                "pitch_delta": 48,
                "roles": ("friendly", "neutral"),
            },
        },
        "marina": {
            "dialog": {
                "speed_mult": 1.11,
                "pitch_delta": 86,
                "roles": ("friendly", "neutral", "cheerful"),
            },
            "narrative": {
                "speed_mult": 1.00,
                "pitch_delta": 42,
                "roles": ("friendly", "neutral", "whisper"),
            },
        },
        "kirill": {
            "dialog": {
                "speed_mult": 1.09,
                "pitch_delta": 64,
                "roles": ("strict", "cheerful", "neutral"),
            },
            "narrative": {
                "speed_mult": 0.99,
                "pitch_delta": 30,
                "roles": ("strict", "neutral"),
            },
        },
        "alena": {
            "dialog": {
                "speed_mult": 1.06,
                "pitch_delta": 42,
                "roles": ("good", "neutral"),
            },
            "narrative": {
                "speed_mult": 0.98,
                "pitch_delta": 18,
                "roles": ("good", "neutral"),
            },
        },
    }
    # ==================== QUALITY PROFILES v3 ====================

    _VOICE_QUALITY_PRESETS = {
        "alena": {"speed": 0.98, "pitch_shift": 16, "preferred_roles": ("neutral", "good")},
        "marina": {"speed": 1.00, "pitch_shift": 18, "preferred_roles": ("friendly", "neutral")},
        "dasha": {"speed": 1.02, "pitch_shift": 26, "preferred_roles": ("cheerful", "friendly")},
        "kirill": {"speed": 0.99, "pitch_shift": 12, "preferred_roles": ("neutral", "strict")},
        "alexander": {"speed": 0.97, "pitch_shift": 10, "preferred_roles": ("neutral", "oratory")},
        "zamira_ru": {
            "speed": 1.00,
            "pitch_shift": 10,
            "preferred_roles": ("cheerful", "friendly", "oratory", "neutral"),
        },
        "yulduz_ru": {
            "speed": 1.00,
            "pitch_shift": 10,
            "preferred_roles": ("cheerful", "friendly", "oratory", "neutral"),
        },
        "saule_ru": {
            "speed": 0.99,
            "pitch_shift": 8,
            "preferred_roles": ("friendly", "cheerful", "oratory", "neutral"),
        },
        "filipp": {
            "speed": 0.99,
            "pitch_shift": 6,
            "preferred_roles": ("oratory", "friendly", "cheerful", "neutral"),
        },
        "ermil": {
            "speed": 0.99,
            "pitch_shift": 6,
            "preferred_roles": ("oratory", "friendly", "cheerful", "neutral"),
        },
        "zahar": {
            "speed": 0.99,
            "pitch_shift": 6,
            "preferred_roles": ("oratory", "friendly", "cheerful", "neutral"),
        },
        "default": {
            "speed": 1.00,
            "pitch_shift": 18,
            "preferred_roles": ("friendly", "cheerful", "oratory", "neutral"),
        },
    }
    _NATURALNESS_ROLE_PRIORITY = {
        "alena": ("good", "cheerful", "friendly", "neutral"),
        "marina": ("friendly", "cheerful", "oratory", "neutral", "whisper"),
        "dasha": ("cheerful", "friendly", "oratory", "neutral"),
        "kirill": ("cheerful", "friendly", "oratory", "strict", "neutral"),
        "alexander": ("cheerful", "friendly", "oratory", "neutral"),
        "zamira_ru": ("cheerful", "friendly", "oratory", "neutral"),
        "yulduz_ru": ("cheerful", "friendly", "oratory", "neutral"),
        "saule_ru": ("friendly", "cheerful", "oratory", "neutral"),
        "filipp": ("oratory", "friendly", "cheerful", "neutral"),
        "ermil": ("oratory", "friendly", "cheerful", "neutral"),
        "zahar": ("oratory", "friendly", "cheerful", "neutral"),
        "default": ("cheerful", "friendly", "oratory", "good", "strict", "neutral", "whisper"),
    }
    _NATURALNESS_LONG_TEXT_THRESHOLD_WORDS = 15
    _NATURALNESS_PITCH_JITTER_MIN = 5
    _NATURALNESS_PITCH_JITTER_MAX = 10

    @classmethod
    def _clamp_speed(cls, speed: str | float | None) -> str:
        try:
            value = float(speed) if speed is not None else 1.0
        except (TypeError, ValueError):
            value = 1.0
        value = max(0.65, min(1.35, value))
        return f"{value:.2f}"

    @classmethod
    def _clamp_pitch_shift(cls, pitch: int | str | None) -> int:
        try:
            value = int(pitch) if pitch is not None else 0
        except (TypeError, ValueError):
            value = 0
        return max(-220, min(220, value))

    def _resolve_quality_profile(
        self,
        text: str,
        voice: str,
        style: str | None,
        speed: str | None,
        pitch_shift: int | None,
    ) -> tuple[str, int, str | None, bool]:
        """Возвращает (speed, pitch_shift, role, use_ssml)."""
        voice_norm = (voice or "").strip().lower()
        preset = self._VOICE_QUALITY_PRESETS.get(voice_norm, self._VOICE_QUALITY_PRESETS["default"])

        resolved_speed = self._clamp_speed(speed or preset["speed"])
        resolved_pitch = self._clamp_pitch_shift(pitch_shift or preset["pitch_shift"])

        # Авто-роль
        role = None
        if not style or style == "default":
            role_candidates = (
                self._get_naturalness_role_candidates(voice)
                if settings.YANDEX_ENHANCED_NATURALNESS
                else preset["preferred_roles"]
            )
            for candidate in role_candidates:
                role = self._select_compatible_role(voice, candidate) or candidate
                break
        else:
            role = self._select_compatible_role(voice, style) or style

        # Auto-SSML threshold is resolved at route level to keep policy unified.
        use_ssml = False

        logger.info(
            f"[QUALITY] voice={voice_norm} speed={resolved_speed} "
            f"pitch={resolved_pitch} role={role} ssml={use_ssml}"
        )
        return resolved_speed, resolved_pitch, role, use_ssml

    _QUALITY_FALLBACK_CODES = set(TTS_QUALITY_REASON_CODES)
    _AVAILABILITY_FALLBACK_CODES = set(TTS_AVAILABILITY_REASON_CODES)
    _ALL_FALLBACK_CODES = set(TTS_ALL_FALLBACK_REASON_CODES)
    _DEFAULT_FALLBACK_POLICY = {code: True for code in _ALL_FALLBACK_CODES}

    @classmethod
    def _alternate_api_key_auth_type(cls, auth_type: str) -> str:
        """Return alternate API key auth type for one-shot 401 fallback."""
        return "Api-Key" if auth_type == "Bearer" else "Bearer"

    def __init__(
        self,
        service_account: Dict[str, Any],
        circuit_failure_threshold: int = 5,
        circuit_recovery_timeout_seconds: int = 120,
    ):
        self.service_account = service_account
        self._iam_token = None
        self._token_expires_monotonic = 0.0
        # asyncio.Lock is safe to create here in Python 3.8+ (loop binding deferred to first use)
        self._token_lock = asyncio.Lock()
        self._ssml_builder = AdvancedSSMLBuilder()
        self._degradation_by_request: Dict[str, list[str]] = {}
        self._fallback_policy = self._resolve_fallback_policy(
            os.environ.get("YANDEX_FALLBACK_POLICY", "all")
        )
        self._breaker = _SimpleCircuitBreaker(
            failure_threshold=circuit_failure_threshold,
            recovery_timeout_seconds=circuit_recovery_timeout_seconds,
        )

        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(60.0, connect=10.0),
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
            follow_redirects=True,
        )

    async def get_iam_token(self) -> str:
        """Get or refresh IAM token - FULLY ASYNC
        IAM токены Yandex живут 12 часов. Обновляем за 1 час до истечения.
        """
        now_mono = time.monotonic()

        # Return cached token if still valid
        if self._iam_token and now_mono < self._token_expires_monotonic:
            remaining = int(self._token_expires_monotonic - now_mono)
            logger.debug(f"Using cached IAM token (expires in {remaining}s)")
            return self._iam_token

        async with self._token_lock:
            # Double-check after lock acquisition
            now_mono = time.monotonic()
            if self._iam_token and now_mono < self._token_expires_monotonic:
                remaining = int(self._token_expires_monotonic - now_mono)
                logger.debug(f"Using cached IAM token (expires in {remaining}s)")
                return self._iam_token

            logger.info("Requesting new IAM token...")

            # Generate new token (Yandex IAM: iss/sub = service_account_id, aud = IAM URL)
            sa_id = self.service_account["service_account_id"]
            now_wall = int(time.time())
            payload = {
                "aud": self.IAM_URL,
                "iss": sa_id,
                "sub": sa_id,
                "iat": now_wall,
                "exp": now_wall + 360,  # JWT expires in 6 minutes
            }

            encoded_jwt = jwt.encode(
                payload,
                self.service_account["private_key"],
                algorithm="PS256",
                headers={"kid": self.service_account["id"]},
            )

            try:
                response = await self.client.post(
                    self.IAM_URL,
                    headers={"Content-Type": "application/json"},
                    json={"jwt": encoded_jwt},
                    timeout=10.0,
                )
                response.raise_for_status()
            except httpx.TimeoutException:
                logger.error("IAM token request timeout")
                raise YandexTimeoutError()
            except httpx.HTTPStatusError as e:
                logger.error(
                    f"IAM token request failed: {e.response.status_code} - {e.response.text[:200]}"
                )
                if e.response.status_code == 401:
                    raise YandexAuthError(
                        "401 IAM token: неверный ключ или права. Проверьте service_account_key.json и роль в каталоге. См. YANDEX_SETUP.md"
                    )
                if e.response.status_code == 403:
                    raise YandexAuthError(
                        "403 IAM token: доступ запрещён. Проверьте роли сервисного аккаунта и folder_id. См. YANDEX_SETUP.md"
                    )
                if e.response.status_code == 429:
                    raise YandexRateLimitError()
                if 500 <= e.response.status_code < 600:
                    raise YandexServerError(e.response.status_code, e.response.text[:200])
                raise YandexAPIError(f"Failed to get IAM token: {e.response.status_code}")
            except httpx.RequestError as e:
                logger.error(f"IAM token request error: {e}")
                raise YandexAPIError(f"Failed to get IAM token: {e}")

            result = response.json()
            iam_token = result.get("iamToken")
            if not iam_token:
                logger.error(f"IAM token response missing iamToken field: {result}")
                raise YandexAPIError("Failed to get IAM token: invalid response format")

            self._iam_token = iam_token
            # IAM токены живут 12 часов (43200 сек). Обновляем за 1 час до истечения.
            self._token_expires_monotonic = time.monotonic() + 39600  # 11h
            logger.info("New IAM token received (valid for 11 hours)")
            return self._iam_token

    @classmethod
    def _resolve_api_key_auth_type(cls, raw_auth_type: str) -> str:
        auth_type = (raw_auth_type or "Bearer").strip()
        if auth_type in cls._ALLOWED_API_KEY_AUTH_TYPES:
            return auth_type

        logger.warning(f"Unsupported YANDEX_API_KEY_HEADER='{auth_type}', fallback to 'Bearer'")
        return "Bearer"

    @classmethod
    def _canonicalize_voice_for_language(cls, voice: str, language: str) -> str:
        voice_norm = (voice or "").strip().lower()
        language_norm = (language or "").strip()
        return cls._LEGACY_VOICE_ALIASES.get(language_norm, {}).get(voice_norm, voice_norm)

    @staticmethod
    def _response_text(response: httpx.Response, max_len: int = 500) -> str:
        raw_text = getattr(response, "text", "")
        if not isinstance(raw_text, str):
            raw_text = str(raw_text)
        return raw_text[:max_len]

    @staticmethod
    def _infer_ssml_mode(text: str) -> str:
        return infer_adaptive_segment_mode(text)

    @staticmethod
    def _resolve_ultra_intensity(ultra_intensity: Optional[str]) -> str:
        allowed = {"soft", "medium", "max"}
        value = (ultra_intensity or settings.ultra_intensity or "medium").strip().lower()
        return value if value in allowed else "medium"

    def _build_ssml(
        self,
        text: str,
        mode: Optional[str] = None,
        ultra_intensity: Optional[str] = None,
    ) -> str:
        mode_key = mode or self._infer_ssml_mode(text)
        resolved_intensity = self._resolve_ultra_intensity(ultra_intensity)
        if settings.YANDEX_ENHANCED_NATURALNESS and ultra_intensity is None:
            resolved_intensity = "soft"
        ssml = self._ssml_builder.build(text, mode=mode_key, intensity=resolved_intensity)
        if settings.YANDEX_ENHANCED_NATURALNESS:
            ssml = self._apply_naturalness_ssml_tuning(text=text, ssml=ssml)
        logger.debug(
            "Advanced SSML built: mode={}, intensity={}, chars={}, preview={}",
            mode_key,
            resolved_intensity,
            len(ssml),
            ssml[:180],
        )
        return ssml

    @staticmethod
    def _count_words(text: str) -> int:
        return len(re.findall(r"[A-Za-zА-Яа-яЁё0-9]+(?:[-'][A-Za-zА-Яа-яЁё0-9]+)?", text or ""))

    def _has_long_sentence(self, text: str) -> bool:
        for sentence in re.split(r"[.!?]+", text or ""):
            if self._count_words(sentence) > self._NATURALNESS_LONG_TEXT_THRESHOLD_WORDS:
                return True
        return False

    def _apply_naturalness_ssml_tuning(self, *, text: str, ssml: str) -> str:
        source = text or ""
        question_text = "?" in source
        long_sentence = self._has_long_sentence(source)
        if not (question_text or long_sentence):
            return ssml

        target_rate = "104%" if question_text else "102%"
        target_pitch = "+3st" if question_text else "+2st"
        tuned = re.sub(r'rate="[^"]+"', f'rate="{target_rate}"', ssml)
        tuned = re.sub(r'pitch="[^"]+"', f'pitch="{target_pitch}"', tuned)
        tuned = re.sub(
            r'<break time="(?:230|240|260|280|360|390|400|520|640|700)ms"/>',
            '<break time="300ms"/>',
            tuned,
        )
        return tuned

    @staticmethod
    def _build_legacy_ssml(text: str) -> str:
        """Build conservative SSML compatible with legacy v1 endpoint fallback."""
        source = (text or "").strip()
        if re.match(r"^\s*<speak[\s>].*</speak>\s*$", source, flags=re.IGNORECASE | re.DOTALL):
            sanitized = re.sub(r"</?prosody[^>]*>", "", source, flags=re.IGNORECASE)
            sanitized = re.sub(r"</?emphasis[^>]*>", "", sanitized, flags=re.IGNORECASE)
            sanitized = re.sub(r"</?p[^>]*>", "", sanitized, flags=re.IGNORECASE)
            return sanitized

        safe = html.escape(source)
        safe = re.sub(r"\n\s*\n", ' <break time="700ms"/> ', safe)
        safe = re.sub(r"([.!?])\s+", r'\1 <break time="400ms"/> ', safe)
        safe = re.sub(r"([,;:])\s+", r'\1 <break time="180ms"/> ', safe)
        return f"<speak>{safe}</speak>"

    @classmethod
    def _pick_role_from_emotion(cls, voice: str, emotion: str) -> str:
        voice_norm = (voice or "").strip().lower()
        emotion_norm = (emotion or "neutral").strip().lower()
        available_roles = cls._VOICE_ROLE_CAPABILITIES.get(voice_norm)
        if not available_roles:
            return ""

        if emotion_norm == "neutral":
            return "neutral" if "neutral" in available_roles else ""

        if emotion_norm == "good":
            for candidate in ("friendly", "cheerful", "good"):
                if candidate in available_roles:
                    return candidate
            return "neutral" if "neutral" in available_roles else ""

        if emotion_norm == "evil":
            for candidate in ("strict", "cheerful"):
                if candidate in available_roles:
                    return candidate
            return "neutral" if "neutral" in available_roles else ""

        return ""

    @classmethod
    def _pick_default_role_for_voice(cls, voice: str) -> str:
        voice_norm = (voice or "").strip().lower()
        available_roles = cls._VOICE_ROLE_CAPABILITIES.get(voice_norm)
        if not available_roles:
            return ""

        if settings.YANDEX_ENHANCED_NATURALNESS:
            preferred_order = cls._NATURALNESS_ROLE_PRIORITY["default"]
        else:
            preferred_order = ("neutral", "cheerful", "friendly", "strict", "good", "whisper")
        for role in preferred_order:
            if role in available_roles:
                return role

        return sorted(available_roles)[0]

    @classmethod
    def _select_compatible_role(
        cls,
        voice: str,
        requested_role: str,
        *,
        request_id: str = "no-id",
        session_id: str = "no-session",
    ) -> str:
        voice_norm = (voice or "").strip().lower()
        requested = (requested_role or "").strip().lower()
        available_roles = cls._VOICE_ROLE_CAPABILITIES.get(voice_norm)
        if not available_roles:
            return requested

        if not requested:
            profile = cls._VOICE_ROLE_PROFILES.get(voice_norm, tuple())
            for candidate in profile:
                if candidate in available_roles:
                    return candidate
            return cls._pick_default_role_for_voice(voice)

        if requested in available_roles:
            return requested

        profile = cls._VOICE_ROLE_PROFILES.get(voice_norm, tuple())
        for candidate in profile:
            if candidate in available_roles and candidate != requested:
                logger.info(
                    "[TTS:{}|sess:{}] reason_code={} -> SAFE_ROLE_SELECTED voice='{}' requested_role='{}' selected_role='{}'",
                    request_id,
                    session_id,
                    TTSReasonCode.ROLE_REJECT.value,
                    voice_norm,
                    requested,
                    candidate,
                )
                return candidate

        fallback_role = cls._pick_default_role_for_voice(voice)
        if fallback_role and fallback_role != requested:
            logger.info(
                "[TTS:{}|sess:{}] reason_code={} -> SAFE_ROLE_SELECTED voice='{}' requested_role='{}' selected_role='{}'",
                request_id,
                session_id,
                TTSReasonCode.ROLE_REJECT.value,
                voice_norm,
                requested,
                fallback_role,
            )
            return fallback_role

        return ""

    def _record_degradation_reason(
        self,
        request_id: str,
        reason_code: TTSReasonCode,
        category: str,
        session_id: str,
        message: str,
    ) -> None:
        rid = request_id or "no-id"
        sid = session_id or "no-session"
        bucket = self._degradation_by_request.setdefault(rid, [])
        if reason_code.value not in bucket:
            bucket.append(reason_code.value)
        logger.warning(
            "[TTS:{}|sess:{}] category={} reason_code={} {}",
            rid,
            sid,
            category,
            reason_code.value,
            message,
        )

    @classmethod
    def _resolve_fallback_policy(cls, raw_policy: Optional[str]) -> Dict[TTSReasonCode, bool]:
        policy = dict(cls._DEFAULT_FALLBACK_POLICY)
        source = (raw_policy or "all").strip()
        if not source:
            return policy

        normalized = source.lower()
        if normalized == "all":
            return {code: True for code in cls._ALL_FALLBACK_CODES}
        if normalized in {"none", "off"}:
            return {code: False for code in cls._ALL_FALLBACK_CODES}

        for token in [part.strip() for part in source.split(",") if part.strip()]:
            sign = "+"
            code_token = token
            if token[0] in {"+", "-"}:
                sign = token[0]
                code_token = token[1:].strip()

            reason_code = parse_tts_reason_code(code_token)
            if reason_code is None or reason_code not in cls._ALL_FALLBACK_CODES:
                logger.warning("Unknown fallback policy token ignored: '{}'", token)
                continue
            policy[reason_code] = sign != "-"

        return policy

    def _is_fallback_allowed(
        self,
        reason_code: TTSReasonCode,
        *,
        category: str,
        allow_quality_degradation: bool,
        request_id: str,
        session_id: str,
    ) -> bool:
        # Some v3 validation outcomes are operational/compatibility constraints,
        # not user-requested quality degradation. Allow fallback to keep synthesis
        # available even when strict quality degradation is disabled.
        if reason_code in {
            TTSReasonCode.EMPTY_UTTERANCE,
            TTSReasonCode.TEXT_TOO_LONG,
            TTSReasonCode.ROLE_REJECT,
            TTSReasonCode.VOICE_REJECTED,
        }:
            category = "availability"

        if category == "quality" and not allow_quality_degradation:
            logger.warning(
                "[TTS:{}|sess:{}] reason_code={} fallback=blocked source=allow_quality_degradation",
                request_id,
                session_id,
                reason_code.value,
            )
            return False

        allowed = self._fallback_policy.get(reason_code, False)
        if not allowed:
            logger.warning(
                "[TTS:{}|sess:{}] reason_code={} fallback=blocked source=policy",
                request_id,
                session_id,
                reason_code.value,
            )
        return allowed

    @staticmethod
    def _blocked_fallback_error(reason_code: TTSReasonCode, detail: str = "") -> YandexAPIError:
        suffix = f" ({detail})" if detail else ""
        return YandexAPIError(
            f"{TTSReasonCode.FALLBACK_POLICY_BLOCKED.value}: {reason_code.value}{suffix}"
        )

    def pop_degradation_reasons(self, request_id: str) -> list[str]:
        rid = (request_id or "").strip()
        if not rid:
            return []
        return self._degradation_by_request.pop(rid, [])

    @staticmethod
    def _build_v3_audio_spec(format: str, sample_rate: str) -> Dict[str, Any]:
        if format == "lpcm":
            return {
                "rawAudio": {
                    "audioEncoding": "LINEAR16_PCM",
                    "sampleRateHertz": int(sample_rate),
                }
            }

        container_type = {"mp3": "MP3", "oggopus": "OGG_OPUS"}.get(format, "MP3")
        return {"containerAudio": {"containerAudioType": container_type}}

    def _should_use_v3(self, normalized_voice: str, effective_role: str) -> bool:
        return normalized_voice in self._VOICE_ROLE_CAPABILITIES

    @classmethod
    def _get_naturalness_role_candidates(cls, voice: str) -> tuple[str, ...]:
        voice_norm = (voice or "").strip().lower()
        available_roles = cls._VOICE_ROLE_CAPABILITIES.get(voice_norm)
        preferred = cls._NATURALNESS_ROLE_PRIORITY.get(
            voice_norm, cls._NATURALNESS_ROLE_PRIORITY["default"]
        )
        if not available_roles:
            return preferred

        filtered = tuple(role for role in preferred if role in available_roles)
        return filtered or tuple(sorted(available_roles))

    def _apply_naturalness_pitch_jitter(self, *, text: str, pitch_shift: int) -> int:
        if not settings.YANDEX_ENHANCED_NATURALNESS:
            return pitch_shift

        if self._count_words(text) <= self._NATURALNESS_LONG_TEXT_THRESHOLD_WORDS:
            return pitch_shift

        jitter = random.randint(
            self._NATURALNESS_PITCH_JITTER_MIN,
            self._NATURALNESS_PITCH_JITTER_MAX,
        )
        if random.choice((True, False)):
            jitter *= -1

        jittered_pitch = self._clamp_pitch_shift((pitch_shift or 0) + jitter)
        logger.debug(
            "Naturalness pitch jitter applied: base={} jitter={} result={}",
            pitch_shift,
            jitter,
            jittered_pitch,
        )
        return jittered_pitch

    @staticmethod
    def _infer_text_energy(text: str, mode: str) -> str:
        source = (text or "").strip()
        lowered = source.lower()
        score = source.count("!") * 2 + source.count("?") + source.count("—")
        score += sum(
            1 for token in ("невероят", "срочно", "важно", "amazing", "wow") if token in lowered
        )
        if mode == "dialog":
            score += 1
        if score >= 6:
            return "intense"
        if score >= 3:
            return "dynamic"
        return "calm"

    def _resolve_ultra_voice_params(
        self,
        *,
        text: str,
        voice: str,
        style: str,
        mode: str,
        speed: str,
        pitch_shift: int,
        request_id: str,
        session_id: str,
        ultra_intensity: str,
    ) -> Tuple[str, int, str]:
        voice_norm = (voice or "").strip().lower()
        mode_key = mode if mode in {"dialog", "narrative"} else "narrative"
        profile = self._VOICE_ULTRA_PROFILES.get(voice_norm, self._VOICE_ULTRA_PROFILES["default"])
        mode_profile = profile.get(mode_key, self._VOICE_ULTRA_PROFILES["default"][mode_key])
        energy = self._infer_text_energy(text, mode_key)

        try:
            base_speed = float(speed)
        except (TypeError, ValueError):
            base_speed = 1.0

        speed_multiplier = float(mode_profile["speed_mult"])
        if energy == "dynamic":
            speed_multiplier += 0.02
        elif energy == "intense":
            speed_multiplier += 0.04
        elif mode_key == "narrative":
            speed_multiplier -= 0.01
        if ultra_intensity == "soft":
            speed_multiplier -= 0.05
        elif ultra_intensity == "max":
            speed_multiplier += 0.05
        resolved_speed = max(0.85, min(1.30, base_speed * speed_multiplier))

        try:
            base_pitch = int(pitch_shift)
        except (TypeError, ValueError):
            base_pitch = 0

        pitch_delta = int(mode_profile["pitch_delta"])
        if energy == "dynamic":
            pitch_delta += 18
        elif energy == "intense":
            pitch_delta += 36
        if ultra_intensity == "soft":
            pitch_delta -= 22
        elif ultra_intensity == "max":
            pitch_delta += 24
        resolved_pitch_shift = max(-300, min(300, base_pitch + pitch_delta))

        selected_role = (style or "").strip().lower()
        if selected_role in {"", "default"}:
            for role in mode_profile["roles"]:
                candidate = self._select_compatible_role(
                    voice,
                    role,
                    request_id=request_id,
                    session_id=session_id,
                )
                if candidate:
                    selected_role = candidate
                    break
            else:
                selected_role = self._pick_default_role_for_voice(voice)

        logger.info(
            "[TTS:{}|sess:{}] ULTRA voice={} mode={} energy={} speed={} pitch_shift={} role={}",
            request_id,
            session_id,
            voice_norm,
            mode_key,
            energy,
            f"{resolved_speed:.2f}",
            resolved_pitch_shift,
            selected_role or "default",
        )
        return f"{resolved_speed:.2f}", resolved_pitch_shift, selected_role

    async def _synthesize_v3(
        self,
        text: str,
        voice: str,
        format: str,
        sample_rate: str,
        iam_token: str,
        folder_id: str,
        speed: str,
        role: str,
        use_ssml: bool,
        volume: float,
        pitch_shift: int,
        request_timeout: float,
        ultra_intensity: str,
        *,
        allow_quality_degradation: bool,
        request_id: str,
        session_id: str,
    ) -> bytes:
        hints = [{"voice": voice}, {"speed": float(speed)}]
        if role:
            hints.append({"role": role})
        if pitch_shift != 0:
            hints.append({"pitchShift": int(pitch_shift)})
        if settings.YANDEX_USE_VOLUME_HINT:
            try:
                volume_value = float(volume)
            except (TypeError, ValueError):
                volume_value = 0.0
            if volume_value != 0.0:
                hints.append({"volume": volume_value})

        loudness_mode = "LUFS" if settings.YANDEX_LUFS_NORMALIZATION else "MAX_PEAK"

        body: Dict[str, Any] = {
            "outputAudioSpec": self._build_v3_audio_spec(format, sample_rate),
            "hints": hints,
            "loudnessNormalizationType": loudness_mode,
        }
        if use_ssml:
            body["ssml"] = self._build_ssml(text, ultra_intensity=ultra_intensity)
        else:
            body["text"] = text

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
        if folder_id:
            headers["x-folder-id"] = folder_id

        request_body = body
        response = await self.client.post(
            self.TTS_URL_V3,
            headers=headers,
            json=request_body,
            timeout=request_timeout,
        )

        error_text = self._response_text(response)
        if (
            response.status_code == 400
            and role
            and any(marker in error_text.lower() for marker in self._ROLE_UNSUPPORTED_MARKERS)
        ):
            if not self._is_fallback_allowed(
                TTSReasonCode.ROLE_REJECT,
                category="quality",
                allow_quality_degradation=allow_quality_degradation,
                request_id=request_id,
                session_id=session_id,
            ):
                raise self._blocked_fallback_error(
                    TTSReasonCode.ROLE_REJECT,
                    "v3 rejected role/style",
                )
            self._record_degradation_reason(
                request_id,
                TTSReasonCode.ROLE_REJECT,
                "quality",
                session_id,
                f"v3 rejected role '{role}', retrying once without role",
            )
            body_without_role = dict(request_body)
            body_without_role["hints"] = [h for h in hints if "role" not in h]
            request_body = body_without_role
            response = await self.client.post(
                self.TTS_URL_V3,
                headers=headers,
                json=request_body,
                timeout=request_timeout,
            )

        error_text = self._response_text(response)
        if (
            response.status_code == 400
            and use_ssml
            and (
                "empty 'utterance'" in error_text.lower()
                or 'empty "utterance"' in error_text.lower()
            )
        ):
            if not self._is_fallback_allowed(
                TTSReasonCode.EMPTY_UTTERANCE,
                category="quality",
                allow_quality_degradation=allow_quality_degradation,
                request_id=request_id,
                session_id=session_id,
            ):
                raise self._blocked_fallback_error(
                    TTSReasonCode.EMPTY_UTTERANCE,
                    "v3 rejected SSML payload",
                )
            self._record_degradation_reason(
                request_id,
                TTSReasonCode.EMPTY_UTTERANCE,
                "quality",
                session_id,
                "v3 returned empty utterance for SSML payload, retrying once with plain text",
            )
            body_plain_text = dict(request_body)
            body_plain_text.pop("ssml", None)
            body_plain_text["text"] = text
            request_body = body_plain_text
            response = await self.client.post(
                self.TTS_URL_V3,
                headers=headers,
                json=request_body,
                timeout=request_timeout,
            )

        if response.status_code != 200:
            error_msg = self._response_text(response, max_len=200) or "Unknown error"
            if response.status_code == 401:
                raise YandexAuthError()
            if response.status_code == 403:
                if "quota" in error_msg.lower():
                    raise YandexQuotaExceededError()
                raise YandexAuthError("Отказано в доступе. Проверьте права сервисного аккаунта.")
            if response.status_code == 429:
                raise YandexRateLimitError()
            if 500 <= response.status_code < 600:
                raise YandexServerError(response.status_code, error_msg)
            raise YandexAPIError(f"TTS v3 API error: {response.status_code} - {error_msg}")

        if not response.content:
            raise YandexAPIError("Empty response from TTS v3 API")

        return response.content

    async def synthesize_with_retry(
        self,
        text: str,
        voice: str,
        language: str,
        format: str,
        sample_rate: str,
        folder_id: str,
        iam_token: str,
        speed: str = "1.0",
        emotion: str = "neutral",
        style: str = "default",
        use_ssml: bool = False,
        pitch_shift: int = 0,
        volume: float = 0.0,
        max_retries: int = 3,
    ) -> bytes:
        """Synthesize text to speech with automatic retry.

        Retries automatically on transient failures (timeout, server errors 5xx, 429)
        using exponential backoff (1s, 2s, 4s...) up to max_retries.

        Does NOT retry on permanent auth errors (401/403).

        По док. Yandex: при сервисном аккаунте folderId НЕ передаём.
        Альтернатива: YANDEX_API_KEY — использовать Api-Key вместо IAM (если 401 с IAM).

        Args:
            text: Text to synthesize
            voice: Voice name (e.g., 'alena', 'filipp')
            language: Language code (e.g., 'ru-RU')
            format: Audio format ('lpcm', 'oggopus', 'mp3')
            sample_rate: Sample rate ('48000', '16000', '8000')
            folder_id: Yandex Cloud folder ID
            iam_token: IAM authentication token
            speed: Speech speed (0.1 to 3.0, default 1.0)
            emotion: Voice emotion ('neutral', 'good', 'evil')
            max_retries: Maximum retry attempts (default 3)

        Returns:
            Audio bytes

        Raises:
            YandexAuthError: Authentication failed (401/403)
            YandexRateLimitError: Rate limit exceeded (429)
            YandexQuotaExceededError: Quota exceeded
            YandexTimeoutError: Request timeout (retried automatically)
            YandexServerError: Server error 5xx (retried automatically)
            YandexAPIError: Other API errors
        """
        retryer = AsyncRetrying(
            stop=stop_after_attempt(max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10) + wait_random(0, 0.5),
            retry=retry_if_exception_type(
                (YandexTimeoutError, YandexServerError, YandexRateLimitError)
            ),
            before_sleep=before_sleep_log(logger, "WARNING"),
            reraise=True,
        )

        async for attempt in retryer:
            with attempt:
                if not self._breaker.allow_request():
                    raise YandexAPIError(
                        "Yandex API temporarily unavailable (circuit breaker is open)."
                    )

                return await self.synthesize(
                    text=text,
                    voice=voice,
                    language=language,
                    format=format,
                    sample_rate=sample_rate,
                    folder_id=folder_id,
                    iam_token=iam_token,
                    speed=speed,
                    emotion=emotion,
                    style=style,
                    use_ssml=use_ssml,
                    pitch_shift=pitch_shift,
                    volume=volume,
                )

        raise YandexAPIError("Synthesis failed after retries")

    async def synthesize_robust(
        self,
        text: str,
        voice: str,
        language: str,
        format: str,
        sample_rate: str,
        folder_id: str,
        iam_token: str,
        speed: str = "1.0",
        emotion: str = "neutral",
        style: str = "default",
        use_ssml: bool = False,
        pitch_shift: int = 0,
        volume: float = 0.0,
        request_id: Optional[str] = None,
        session_id: Optional[str] = None,
        max_transport_retries: int = 4,
        allow_quality_degradation: bool = True,
        ultra_intensity: Optional[str] = None,
    ) -> bytes:
        """Transport-hardened synthesis entrypoint with request-aware retries.

        Retries only transport-layer faults and preserves business fallback logic
        already implemented in ``synthesize``.
        """
        rid = request_id or uuid.uuid4().hex[:8]
        sid = session_id or "no-session"
        retry_policy = YandexRetryPolicy(
            max_attempts=max_transport_retries,
            base_backoff_seconds=0.6,
            jitter_max_ms=500,
            rate_limit_backoff_seconds=2.0,
        )

        if not self._breaker.allow_request():
            raise YandexAPIError("Yandex API temporarily unavailable (circuit breaker is open).")

        retryer = retry_policy.build_retryer(rid, sid)

        try:
            async for attempt in retryer:
                with attempt:
                    attempt_number = attempt.retry_state.attempt_number
                    # Increase read timeout progressively for unstable upstream connections.
                    request_timeout = 60.0 + 15.0 * (attempt_number - 1)
                    return await self.synthesize(
                        text=text,
                        voice=voice,
                        language=language,
                        format=format,
                        sample_rate=sample_rate,
                        folder_id=folder_id,
                        iam_token=iam_token,
                        speed=speed,
                        emotion=emotion,
                        style=style,
                        use_ssml=use_ssml,
                        pitch_shift=pitch_shift,
                        volume=volume,
                        request_timeout=request_timeout,
                        _passthrough_transport_errors=True,
                        request_id=rid,
                        session_id=sid,
                        allow_quality_degradation=allow_quality_degradation,
                        ultra_intensity=ultra_intensity,
                    )
        except Exception as exc:
            if retry_policy.is_retryable_exception(exc):
                self._breaker.record_failure()
                self._record_degradation_reason(
                    rid,
                    TTSReasonCode.TRANSPORT_RETRY_EXHAUSTED,
                    "availability",
                    sid,
                    f"transport retries exhausted after {max_transport_retries} attempts",
                )
                logger.error(
                    "[TTS:{}|sess:{}] transport retries exhausted after {} attempts: {}",
                    rid,
                    sid,
                    max_transport_retries,
                    str(exc)[:300],
                )
                if isinstance(exc, httpx.TimeoutException):
                    raise YandexTimeoutError()
                raise YandexAPIError(f"Transport synthesis failure after retries: {exc}")
            raise

    async def synthesize(
        self,
        text: str,
        voice: str,
        language: str,
        format: str,
        sample_rate: str,
        folder_id: str,
        iam_token: str,
        speed: str = "1.0",
        emotion: str = "neutral",
        style: str = "default",
        use_ssml: bool = False,
        pitch_shift: int = 0,
        volume: float = 0.0,
        request_timeout: float = 60.0,
        _passthrough_transport_errors: bool = False,
        request_id: str = "no-id",
        session_id: str = "no-session",
        allow_quality_degradation: bool = True,
        ultra_intensity: Optional[str] = None,
    ) -> bytes:
        """Synthesize text to speech - FULLY ASYNC.

        По док. Yandex: при сервисном аккаунте folderId НЕ передаём.
        Альтернатива: YANDEX_API_KEY — использовать Api-Key вместо IAM (если 401 с IAM).
        """
        voice = self._canonicalize_voice_for_language(voice, language)
        logger.info(
            f"Synthesize: text_len={len(text)}, voice={voice}, lang={language}, "
            f"format={format}, speed={speed}, pitch_shift={pitch_shift}, emotion={emotion}"
        )
        logger.debug(f"IAM token: {iam_token[:20] if iam_token else 'None'}...")

        effective_emotion = (emotion or "neutral").strip().lower()
        effective_role = ""
        normalized_voice = (voice or "").strip().lower()
        ultra_mode = self._infer_ssml_mode(text)
        resolved_ultra_intensity = self._resolve_ultra_intensity(ultra_intensity)
        speed, pitch_shift, ultra_role = self._resolve_ultra_voice_params(
            text=text,
            voice=voice,
            style=style,
            mode=ultra_mode,
            speed=speed,
            pitch_shift=pitch_shift,
            request_id=request_id,
            session_id=session_id,
            ultra_intensity=resolved_ultra_intensity,
        )
        if ultra_role and (not style or style == "default"):
            style = ultra_role
        if normalized_voice not in self._V1_EMOTION_SUPPORTED_VOICES:
            if style and style != "default":
                effective_role = style
            else:
                effective_role = self._pick_role_from_emotion(voice, effective_emotion)
                if not effective_role:
                    effective_role = self._pick_default_role_for_voice(voice)
            effective_role = self._select_compatible_role(
                voice,
                effective_role,
                request_id=request_id,
                session_id=session_id,
            )
            if effective_emotion != "neutral":
                logger.info(
                    "Voice '{}' does not support v1 emotion='{}'; using role='{}' and neutral emotion",
                    voice,
                    effective_emotion,
                    effective_role or "default",
                )
            effective_emotion = "neutral"
        elif style and style != "default":
            effective_role = style

        # === QUALITY PROFILE RESOLVER ===
        resolved_speed, resolved_pitch, resolved_role, effective_use_ssml = (
            self._resolve_quality_profile(
                text=text,
                voice=voice,
                style=style,
                speed=speed,
                pitch_shift=pitch_shift,
            )
        )
        effective_use_ssml = bool(use_ssml or effective_use_ssml)
        speed = resolved_speed
        pitch_shift = self._apply_naturalness_pitch_jitter(text=text, pitch_shift=resolved_pitch)
        if resolved_role and resolved_role != "default":
            effective_role = resolved_role

        use_v3 = self._should_use_v3(normalized_voice, effective_role)

        # Build common data dict
        data = {
            "lang": language,
            "voice": voice,
            "format": format,
            "sampleRateHertz": sample_rate,
            "speed": speed,
            "emotion": effective_emotion,
        }
        if effective_use_ssml:
            data["ssml"] = self._build_legacy_ssml(text)
        else:
            data["text"] = text
        if effective_role:
            data["role"] = effective_role

        api_key = settings.yandex_api_key
        api_key_auth_type = None
        if api_key:
            # API key auth mode
            api_key_auth_type = self._resolve_api_key_auth_type(
                os.environ.get("YANDEX_API_KEY_HEADER", "Api-Key")
            )
            auth_val = f"{api_key_auth_type} {api_key}"
            headers = {
                "Authorization": auth_val,
                "Content-Type": "application/x-www-form-urlencoded",
            }
            if folder_id:
                headers["x-folder-id"] = folder_id
                data["folderId"] = folder_id
        else:
            # IAM token auth mode
            headers = {
                "Authorization": f"Bearer {iam_token}",
                "Content-Type": "application/x-www-form-urlencoded",
            }
            logger.debug("Using IAM auth, no folderId in request body")

        try:
            if use_v3:
                try:
                    v3_audio = await self._synthesize_v3(
                        text=text,
                        voice=voice,
                        format=format,
                        sample_rate=sample_rate,
                        iam_token=iam_token,
                        folder_id=folder_id,
                        speed=speed,
                        role=effective_role,
                        use_ssml=effective_use_ssml,
                        volume=volume,
                        pitch_shift=pitch_shift,
                        request_timeout=request_timeout,
                        ultra_intensity=resolved_ultra_intensity,
                        allow_quality_degradation=allow_quality_degradation,
                        request_id=request_id,
                        session_id=session_id,
                    )
                    self._breaker.record_success()
                    return v3_audio
                except YandexServerError as v3_server_error:
                    if v3_server_error.user_message and any(
                        marker in (v3_server_error.user_message or "") for marker in ("404", "503")
                    ):
                        if not self._is_fallback_allowed(
                            TTSReasonCode.V3_UNAVAILABLE,
                            category="availability",
                            allow_quality_degradation=allow_quality_degradation,
                            request_id=request_id,
                            session_id=session_id,
                        ):
                            raise
                        self._record_degradation_reason(
                            request_id,
                            TTSReasonCode.V3_UNAVAILABLE,
                            "availability",
                            session_id,
                            f"v3 unavailable ({v3_server_error.user_message}), fallback to v1",
                        )
                    elif "404" in str(v3_server_error) or "503" in str(v3_server_error):
                        if not self._is_fallback_allowed(
                            TTSReasonCode.V3_UNAVAILABLE,
                            category="availability",
                            allow_quality_degradation=allow_quality_degradation,
                            request_id=request_id,
                            session_id=session_id,
                        ):
                            raise
                        self._record_degradation_reason(
                            request_id,
                            TTSReasonCode.V3_UNAVAILABLE,
                            "availability",
                            session_id,
                            "v3 unavailable, fallback to v1",
                        )
                    else:
                        raise
                except YandexAPIError as v3_error:
                    v3_err_text = str(v3_error).lower()
                    if "404" in v3_err_text or "503" in v3_err_text:
                        if not self._is_fallback_allowed(
                            TTSReasonCode.V3_UNAVAILABLE,
                            category="availability",
                            allow_quality_degradation=allow_quality_degradation,
                            request_id=request_id,
                            session_id=session_id,
                        ):
                            raise
                        self._record_degradation_reason(
                            request_id,
                            TTSReasonCode.V3_UNAVAILABLE,
                            "availability",
                            session_id,
                            "v3 unavailable, fallback to v1",
                        )
                    elif "empty 'utterance'" in v3_err_text or 'empty "utterance"' in v3_err_text:
                        if not self._is_fallback_allowed(
                            TTSReasonCode.EMPTY_UTTERANCE,
                            category="quality",
                            allow_quality_degradation=allow_quality_degradation,
                            request_id=request_id,
                            session_id=session_id,
                        ):
                            raise self._blocked_fallback_error(TTSReasonCode.EMPTY_UTTERANCE)
                        self._record_degradation_reason(
                            request_id,
                            TTSReasonCode.EMPTY_UTTERANCE,
                            "quality",
                            session_id,
                            "v3 returned empty utterance validation, fallback to v1",
                        )
                    elif "too long text" in v3_err_text:
                        if not self._is_fallback_allowed(
                            TTSReasonCode.TEXT_TOO_LONG,
                            category="quality",
                            allow_quality_degradation=allow_quality_degradation,
                            request_id=request_id,
                            session_id=session_id,
                        ):
                            raise self._blocked_fallback_error(TTSReasonCode.TEXT_TOO_LONG)
                        self._record_degradation_reason(
                            request_id,
                            TTSReasonCode.TEXT_TOO_LONG,
                            "quality",
                            session_id,
                            "v3 rejected text length, fallback to v1",
                        )
                    else:
                        raise

            request_data = data
            response = await self.client.post(
                self.TTS_URL,
                headers=headers,
                data=request_data,
                timeout=request_timeout,
            )

            # One-shot fallback for API key auth header type mismatch.
            if response.status_code == 401 and api_key and api_key_auth_type:
                alt_auth_type = self._alternate_api_key_auth_type(api_key_auth_type)
                alt_headers = dict(headers)
                alt_headers["Authorization"] = f"{alt_auth_type} {api_key}"
                logger.warning(
                    "TTS API 401 with API key auth type '{}', retrying once with '{}'",
                    api_key_auth_type,
                    alt_auth_type,
                )
                retry_response = await self.client.post(
                    self.TTS_URL,
                    headers=alt_headers,
                    data=data,
                    timeout=request_timeout,
                )
                if retry_response.status_code == 200 and retry_response.content:
                    logger.info("TTS API auth header fallback succeeded with '{}'", alt_auth_type)
                    self._breaker.record_success()
                    return retry_response.content
                response = retry_response

            # One-shot fallback for unsupported non-neutral emotion.
            error_text = self._response_text(response)
            if (
                response.status_code == 400
                and emotion != "neutral"
                and any(
                    marker in error_text.lower() for marker in self._EMOTION_UNSUPPORTED_MARKERS
                )
            ):
                if not self._is_fallback_allowed(
                    TTSReasonCode.EMOTION_UNSUPPORTED,
                    category="quality",
                    allow_quality_degradation=allow_quality_degradation,
                    request_id=request_id,
                    session_id=session_id,
                ):
                    raise self._blocked_fallback_error(TTSReasonCode.EMOTION_UNSUPPORTED)
                neutral_data = dict(request_data)
                neutral_data["emotion"] = "neutral"
                self._record_degradation_reason(
                    request_id,
                    TTSReasonCode.EMOTION_UNSUPPORTED,
                    "quality",
                    session_id,
                    f"v1 rejected emotion '{emotion}', retrying with neutral emotion",
                )
                request_data = neutral_data
                neutral_response = await self.client.post(
                    self.TTS_URL,
                    headers=headers,
                    data=request_data,
                    timeout=request_timeout,
                )
                if neutral_response.status_code == 200 and neutral_response.content:
                    logger.info("TTS emotion fallback succeeded with neutral")
                    self._breaker.record_success()
                    return neutral_response.content
                response = neutral_response

            # One-shot fallback for unsupported role/style.
            error_text = self._response_text(response)
            if (
                response.status_code == 400
                and data.get("role")
                and any(marker in error_text.lower() for marker in self._ROLE_UNSUPPORTED_MARKERS)
            ):
                if not self._is_fallback_allowed(
                    TTSReasonCode.ROLE_REJECT,
                    category="quality",
                    allow_quality_degradation=allow_quality_degradation,
                    request_id=request_id,
                    session_id=session_id,
                ):
                    raise self._blocked_fallback_error(TTSReasonCode.ROLE_REJECT)
                role_data = dict(request_data)
                dropped_role = role_data.pop("role", None)
                self._record_degradation_reason(
                    request_id,
                    TTSReasonCode.ROLE_REJECT,
                    "quality",
                    session_id,
                    f"v1 rejected role/style '{dropped_role}', retrying without role",
                )
                request_data = role_data
                role_response = await self.client.post(
                    self.TTS_URL,
                    headers=headers,
                    data=request_data,
                    timeout=request_timeout,
                )
                if role_response.status_code == 200 and role_response.content:
                    logger.info("TTS role/style fallback succeeded without role")
                    self._breaker.record_success()
                    return role_response.content
                response = role_response

            # One-shot fallback for unsupported voice in v1 endpoint.
            error_text = self._response_text(response)
            if (
                response.status_code == 400
                and "unsupported voice" in error_text.lower()
                and language in self._V1_SAFE_VOICE_BY_LANGUAGE
            ):
                if not self._is_fallback_allowed(
                    TTSReasonCode.VOICE_REJECTED,
                    category="quality",
                    allow_quality_degradation=allow_quality_degradation,
                    request_id=request_id,
                    session_id=session_id,
                ):
                    raise self._blocked_fallback_error(TTSReasonCode.VOICE_REJECTED)
                fallback_voice = self._V1_SAFE_VOICE_BY_LANGUAGE[language]
                if fallback_voice != request_data.get("voice"):
                    voice_data = dict(request_data)
                    voice_data["voice"] = fallback_voice
                    voice_data.pop("role", None)
                    self._record_degradation_reason(
                        request_id,
                        TTSReasonCode.VOICE_REJECTED,
                        "quality",
                        session_id,
                        (
                            f"v1 rejected voice '{request_data.get('voice')}', "
                            f"retrying with fallback voice '{fallback_voice}'"
                        ),
                    )
                    request_data = voice_data
                    voice_response = await self.client.post(
                        self.TTS_URL,
                        headers=headers,
                        data=request_data,
                        timeout=request_timeout,
                    )
                    if voice_response.status_code == 200 and voice_response.content:
                        logger.info("TTS voice fallback succeeded with '{}'", fallback_voice)
                        self._breaker.record_success()
                        return voice_response.content
                    response = voice_response

            # Handle HTTP errors with specific exceptions
            if response.status_code != 200:
                error_msg = self._response_text(response, max_len=200) or "Unknown error"
                logger.error(f"TTS API error {response.status_code}: {error_msg}")

                if response.status_code == 401:
                    raise YandexAuthError()
                elif response.status_code == 403:
                    if "quota" in error_msg.lower():
                        raise YandexQuotaExceededError()
                    raise YandexAuthError(
                        "Отказано в доступе. Проверьте права сервисного аккаунта."
                    )
                elif response.status_code == 429:
                    self._breaker.record_failure()
                    raise YandexRateLimitError()
                elif 500 <= response.status_code < 600:
                    self._breaker.record_failure()
                    raise YandexServerError(response.status_code, error_msg)
                else:
                    raise YandexAPIError(f"TTS API error: {response.status_code} - {error_msg}")

            if not response.content:
                raise YandexAPIError("Empty response from TTS API")

            self._breaker.record_success()
            return response.content

        except httpx.TimeoutException:
            if _passthrough_transport_errors:
                raise
            logger.error("TTS synthesis timeout")
            self._breaker.record_failure()
            raise YandexTimeoutError()
        except httpx.RequestError as e:
            if _passthrough_transport_errors:
                raise
            logger.error(f"TTS synthesis request failed: {e}")
            self._breaker.record_failure()
            raise YandexAPIError(f"TTS synthesis failed: {e}")

    async def close(self) -> None:
        """Close the HTTP client"""
        await self.client.aclose()

    async def __aenter__(self) -> "YandexClient":
        """Async context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit - ensures client is closed"""
        await self.close()

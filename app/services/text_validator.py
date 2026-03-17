"""Input validation service for synthesis requests."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..constants import TEXT_MAX_LENGTH, VALID_FORMATS, VALID_SAMPLE_RATES
from ..exceptions import ValidationError
from ..text_sanitizer import TextSanitizer

_VALID_STYLES = {
    "default",
    "neutral",
    "good",
    "evil",
    "friendly",
    "strict",
    "whisper",
    "modern",
    "classic",
}

_SSML_TAG_RE = re.compile(r"<\s*(speak|break|prosody|phoneme|sub|voice)\b", re.IGNORECASE)


@dataclass(frozen=True)
class ValidationResult:
    """Validated input payload returned to synthesis pipeline."""

    sanitized_text: str
    contains_ssml: bool


def detect_ssml(text: str) -> bool:
    """Return True if text contains common SSML tags."""
    return bool(_SSML_TAG_RE.search(text or ""))


def validate_and_sanitize_input(
    *,
    text: str,
    voice: str,
    voice_ru: str,
    voice_en: str,
    format: str,
    sample_rate: str,
    language: str,
    speed: str,
    pitch_shift: int,
    emotion: str,
    style: str,
    use_ssml: bool,
    text_sanitizer: TextSanitizer,
) -> ValidationResult:
    """Validate synthesis inputs and return sanitized text with SSML detection metadata."""
    if language not in ("ru-RU", "en-US", "mixed"):
        raise ValidationError("Неподдерживаемый язык. Используйте ru-RU, en-US или mixed.")

    sanitized_text = text_sanitizer.sanitize(text, max_length=TEXT_MAX_LENGTH)

    text_sanitizer.validate_format(format, list(VALID_FORMATS))
    text_sanitizer.validate_sample_rate(sample_rate, list(VALID_SAMPLE_RATES))

    try:
        speed_value = float(speed)
    except (TypeError, ValueError):
        raise ValidationError("Неподдерживаемая скорость речи. Допустимо: от 0.1 до 3.0")
    if not 0.1 <= speed_value <= 3.0:
        raise ValidationError("Неподдерживаемая скорость речи. Допустимо: от 0.1 до 3.0")

    try:
        pitch_value = int(pitch_shift)
    except (TypeError, ValueError):
        raise ValidationError("Неподдерживаемый pitch_shift. Допустимо: от -1000 до 1000")
    if not -1000 <= pitch_value <= 1000:
        raise ValidationError("Неподдерживаемый pitch_shift. Допустимо: от -1000 до 1000")

    allowed_emotions = {"neutral", "good", "evil"}
    if not emotion or str(emotion).strip().lower() not in allowed_emotions:
        raise ValidationError("Неподдерживаемая эмоция. Используйте: neutral, good или evil")

    if not style:
        style = "default"
    style_normalized = str(style).strip().lower()
    if style_normalized not in _VALID_STYLES:
        raise ValidationError(
            "Неподдерживаемый стиль (role). Используйте: default, neutral, good, evil, "
            "friendly, strict, whisper, modern или classic"
        )

    if not isinstance(use_ssml, bool):
        raise ValidationError("Параметр SSML должен быть булевым значением")

    if language == "mixed":
        if not voice_ru:
            raise ValidationError("Голос для русского обязателен в режиме микс.")
        if voice_en:
            pass
    elif not voice:
        raise ValidationError("Voice is required.")

    return ValidationResult(sanitized_text=sanitized_text, contains_ssml=detect_ssml(text))

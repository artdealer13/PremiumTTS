from __future__ import annotations

import pytest

from app.exceptions import ValidationError
from app.services.text_validator import ValidationResult, detect_ssml, validate_and_sanitize_input


class _DummySanitizer:
    def sanitize(self, text: str, max_length: int) -> str:
        return text.strip()[:max_length]

    def validate_format(self, format: str, allowed_formats: list[str]) -> None:
        if format not in allowed_formats:
            raise ValidationError("bad format")

    def validate_sample_rate(self, sample_rate: str, allowed_rates: list[str]) -> None:
        if sample_rate not in allowed_rates:
            raise ValidationError("bad sample rate")


def test_detect_ssml_identifies_common_tags():
    assert detect_ssml("<speak>Hello</speak>") is True
    assert detect_ssml("plain text only") is False


def test_validate_and_sanitize_input_accepts_valid_payload():
    result = validate_and_sanitize_input(
        text="  <speak>Hello</speak>  ",
        voice="oksana",
        voice_ru="oksana",
        voice_en="john",
        format="mp3",
        sample_rate="48000",
        language="ru-RU",
        speed="1.2",
        pitch_shift=0,
        emotion="neutral",
        style="default",
        use_ssml=False,
        text_sanitizer=_DummySanitizer(),
    )

    assert isinstance(result, ValidationResult)
    assert result.sanitized_text == "<speak>Hello</speak>"
    assert result.contains_ssml is True


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"language": "de-DE"}, "Неподдерживаемый язык"),
        ({"speed": "fast"}, "Неподдерживаемая скорость речи"),
        ({"speed": "0.05"}, "Неподдерживаемая скорость речи"),
        ({"pitch_shift": "abc"}, "Неподдерживаемый pitch_shift"),
        ({"pitch_shift": 1001}, "Неподдерживаемый pitch_shift"),
        ({"emotion": "sad"}, "Неподдерживаемая эмоция"),
        ({"style": "retro"}, "Неподдерживаемый стиль"),
        ({"use_ssml": "yes"}, "Параметр SSML должен быть булевым значением"),
        (
            {"language": "mixed", "voice_ru": "", "voice": "oksana"},
            "Голос для русского обязателен в режиме микс",
        ),
        ({"language": "ru-RU", "voice": ""}, "Voice is required."),
    ],
)
def test_validate_and_sanitize_input_rejects_invalid_values(kwargs, message):
    base_kwargs = dict(
        text="hello",
        voice="oksana",
        voice_ru="oksana",
        voice_en="john",
        format="mp3",
        sample_rate="48000",
        language="ru-RU",
        speed="1.0",
        pitch_shift=0,
        emotion="neutral",
        style="default",
        use_ssml=False,
        text_sanitizer=_DummySanitizer(),
    )
    base_kwargs.update(kwargs)

    with pytest.raises(ValidationError, match=message):
        validate_and_sanitize_input(**base_kwargs)
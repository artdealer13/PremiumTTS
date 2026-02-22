from typing import Optional

from fastapi import HTTPException


_ALLOWED_PREVIEW_LANGUAGES = ("ru-RU", "en-US")


def normalize_output_type(output_type: Optional[str]) -> str:
    """Normalize requested output type to supported domain values."""
    value = (output_type or "combined").strip().lower()
    return value if value in {"combined", "separate"} else "combined"


def ensure_preview_language(language: str) -> str:
    """Validate voice-preview language query parameter."""
    if language not in _ALLOWED_PREVIEW_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported language for preview. Use ru-RU or en-US.",
        )
    return language

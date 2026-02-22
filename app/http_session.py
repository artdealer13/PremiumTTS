import uuid
from typing import Optional, Dict, Any

from fastapi import Request
from fastapi.responses import Response

from .http_validation import normalize_output_type


_SESSION_COOKIE_MAX_AGE = 31536000


def get_or_create_session_id(request: Request) -> str:
    """Read session_id from cookie or generate a new one."""
    return request.cookies.get("session_id") or str(uuid.uuid4())


async def prepare_synthesis_request_context(
    request: Request,
    voice: str,
    language: str,
    voice_ru_override: Optional[str],
    voice_en_override: Optional[str],
    output_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Build common synthesis request context used by HTTP endpoints."""
    from .database import async_get_or_create_user

    session_id = get_or_create_session_id(request)
    user_id = await async_get_or_create_user(session_id)

    voice_ru = voice_ru_override or voice
    voice_en = voice_en_override if (voice_en_override and language == "mixed") else voice_ru

    return {
        "session_id": session_id,
        "user_id": user_id,
        "voice_ru": voice_ru,
        "voice_en": voice_en,
        "output_type": normalize_output_type(output_type),
    }


def set_session_cookie(response: Response, session_id: str) -> None:
    """Attach persistent session_id cookie to response."""
    response.set_cookie("session_id", session_id, max_age=_SESSION_COOKIE_MAX_AGE)

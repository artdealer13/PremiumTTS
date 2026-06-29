"""
Yandex Cloud client for Magnolia TTS.
synthesize(text, voice, role, speed) -> MP3 bytes
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
from typing import Final

import httpx

from .config import settings

VOICE_ROLE_CAPABILITIES = {
    "lera":      {"neutral", "friendly"},
    "alexander": {"neutral", "good"},
}

_log = logging.getLogger(__name__)

TTS_URL: Final[str] = "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"
_TIMEOUT = httpx.Timeout(60.0, connect=20.0)
_RETRIES = 2

_http_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=_TIMEOUT, http2=False)
    return _http_client


def _auth_headers() -> dict[str, str]:
    api_key = (settings.yandex_api_key or "").strip()
    folder_id = (settings.yandex_folder_id or "").strip()
    if not api_key or not folder_id:
        raise ValueError("YANDEX_API_KEY и YANDEX_FOLDER_ID должны быть заполнены в .env")
    return {
        "Authorization": f"Api-Key {api_key}",
        "x-folder-id": folder_id,
        "Content-Type": "application/json",
    }


def _build_payload(text: str, voice: str, role: str, speed: float) -> dict:
    allowed_roles = VOICE_ROLE_CAPABILITIES.get(voice, set())
    safe_role = role if role in allowed_roles else "neutral"

    return {
        "text": text,
        "outputAudioSpec": {"containerAudio": {"containerAudioType": "MP3"}},
        "hints": [
            {"voice": voice},
            {"role": safe_role},
            {"speed": speed},
        ],
        "loudnessNormalizationType": "LUFS",
    }


def collect_audio_from_ndjson(text: str) -> bytes:
    audio = bytearray()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            chunk = json.loads(line)
        except json.JSONDecodeError:
            continue
        data = chunk.get("result", {}).get("audioChunk", {}).get("data")
        if data:
            audio.extend(base64.b64decode(data))
    return bytes(audio)


def _http_error_message(status_code: int, body: str) -> str:
    hints = {
        401: "Проверьте YANDEX_API_KEY.",
        403: "Нет роли ai.speechkit.tts.user для этого folder_id.",
        400: "Неверный запрос: голос, роль или слишком длинный текст.",
        429: "Превышен лимит запросов SpeechKit.",
        500: "Внутренняя ошибка SpeechKit — повторите позже.",
    }
    hint = hints.get(status_code, "")
    short_body = (body or "").strip()[:300]
    return f"SpeechKit HTTP {status_code}: {hint} {short_body}".strip()


async def synthesize(text: str, voice: str, role: str, speed: float) -> bytes:
    """Синтезирует текст → MP3 bytes. Retry на таймауты и 429."""
    headers = _auth_headers()
    payload = _build_payload(text, voice, role, speed)

    _log.info("SpeechKit: voice=%s role=%s speed=%s len=%d",
              voice, payload["hints"][1]["role"], speed, len(text))

    for attempt in range(1, _RETRIES + 2):
        try:
            resp = await _get_client().post(TTS_URL, headers=headers, json=payload)

            if resp.status_code == 429:
                _log.warning("Rate limit (429), retry %d...", attempt)
                await asyncio.sleep(attempt * 2)
                continue

            if resp.status_code != 200:
                raise RuntimeError(_http_error_message(resp.status_code, resp.text))

            audio = collect_audio_from_ndjson(resp.text)
            if not audio:
                raise RuntimeError("SpeechKit вернул пустой ответ")

            _log.info("SpeechKit OK: %d bytes", len(audio))
            return audio

        except (httpx.ConnectTimeout, httpx.ConnectError) as exc:
            if attempt <= _RETRIES:
                _log.warning("Попытка %d не удалась, повтор...", attempt)
                await asyncio.sleep(attempt)
                continue
            raise RuntimeError(
                "Не удалось подключиться к Yandex SpeechKit. "
                "Проверьте интернет, VPN или фаервол."
            ) from exc

        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "Yandex SpeechKit не ответил вовремя. Попробуйте позже."
            ) from exc

    raise RuntimeError("SpeechKit: все попытки исчерпаны")

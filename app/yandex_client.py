"""
Yandex Cloud client for Magnolia TTS.

Public coroutine:
  synthesize_v3(text, ...) -> SpeechKit v3, returns MP3 bytes
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
from typing import Final

import httpx

from .config import settings

VOICE_ROLE_CAPABILITIES = {
    "lera":      {"neutral", "friendly"},
    "alexander": {"neutral", "good"},
}

_log = logging.getLogger(__name__)

TTS_URL: Final[str] = "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"
SPEECHKIT_TIMEOUT = httpx.Timeout(60.0, connect=20.0)
SPEECHKIT_CONNECT_RETRIES = 2


def validate_config() -> None:
    api_key = (settings.yandex_api_key or "").strip()
    folder_id = (settings.yandex_folder_id or "").strip()
    if not api_key or not folder_id:
        raise ValueError("API Keys missing")


def _auth_headers() -> dict[str, str]:
    validate_config()
    return {
        "Authorization": f"Api-Key {settings.yandex_api_key.strip()}",
        "x-folder-id": settings.yandex_folder_id.strip(),
    }


def clean_text(text: str) -> str:
    """Удаляет XML/SSML-мусор, но сохраняет '+', 'sil<[ms]>', '**', [[phoneme]]."""
    raw = (text or "").replace("```", " ")
    raw = re.sub(r"sil<\[(\d+)\]>", r"__SIL_\1__", raw)
    raw = re.sub(r"<[^>]*>", " ", raw, flags=re.IGNORECASE)
    raw = re.sub(r"__SIL_(\d+)__", r"sil<[\1]>", raw)
    raw = re.sub(r"\s+", " ", raw).strip()
    return raw


def _speechkit_http_error(status_code: int, body: str) -> str:
    hints = {
        401: "Проверьте YANDEX_API_KEY или IAM-токен (Authorization: Bearer ...).",
        403: "У сервисного аккаунта нет роли ai.speechkit.tts.user в этом folder_id.",
        400: "Неверный JSON: голос, роль, формат аудио или слишком длинный текст.",
        405: "Нужен POST, а не GET.",
        429: "Превышен лимит запросов SpeechKit.",
        500: "Внутренняя ошибка SpeechKit — повторите позже.",
    }
    hint = hints.get(status_code, "См. тело ответа API.")
    body_short = (body or "").strip()[:500]
    if body_short:
        return f"SpeechKit HTTP {status_code}: {hint} Ответ: {body_short}"
    return f"SpeechKit HTTP {status_code}: {hint}"


async def _request_speechkit_audio(headers: dict[str, str], payload: dict) -> bytes:
    """POST к SpeechKit v3 — тот же способ, что в рабочем curl/скрипте."""
    request_headers = {**headers, "Content-Type": "application/json"}
    last_error: Exception | None = None

    for attempt in range(1, SPEECHKIT_CONNECT_RETRIES + 2):
        try:
            async with httpx.AsyncClient(timeout=SPEECHKIT_TIMEOUT, http2=False) as client:
                resp = await client.post(TTS_URL, headers=request_headers, json=payload)
            if resp.status_code != 200:
                message = _speechkit_http_error(resp.status_code, resp.text)
                raise RuntimeError(message)
            audio = collect_audio_from_ndjson(resp.text)
            if not audio:
                raise RuntimeError("SpeechKit v3 returned no audio data (empty response)")
            return audio
        except (httpx.ConnectTimeout, httpx.ConnectError) as exc:
            last_error = exc
            if attempt <= SPEECHKIT_CONNECT_RETRIES:
                _log.warning("SpeechKit connect attempt %d failed, retrying...", attempt)
                await asyncio.sleep(attempt)
                continue
            raise

    if last_error:
        raise last_error
    raise RuntimeError("SpeechKit v3 request failed")


def collect_audio_from_ndjson(text: str) -> bytes:
    """Собирает MP3/WAV/OGG из NDJSON-ответа SpeechKit v3."""
    audio = bytearray()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            chunk_json = json.loads(line)
        except json.JSONDecodeError:
            continue
        audio_base64 = chunk_json.get("result", {}).get("audioChunk", {}).get("data")
        if audio_base64:
            audio.extend(base64.b64decode(audio_base64))
    return bytes(audio)


def _describe_exception(exc: Exception) -> str:
    if isinstance(exc, httpx.ConnectTimeout):
        return (
            "ConnectTimeout: не удалось подключиться к Yandex SpeechKit "
            "(tts.api.cloud.yandex.net). Проверьте интернет, VPN/прокси или фаервол."
        )
    if isinstance(exc, httpx.TimeoutException):
        return "Timeout: Yandex SpeechKit слишком долго не отвечает. Попробуйте позже."
    if isinstance(exc, httpx.NetworkError):
        return f"{type(exc).__name__}: ошибка сети при подключении к Yandex SpeechKit"

    message = str(exc).strip()
    if message:
        return f"{type(exc).__name__}: {message}"
    return type(exc).__name__


def _build_speechkit_payload(
    text: str,
    voice: str,
    role: str,
    speed: float,
    pitch_shift: int,
    container: str | None = None,
) -> dict:
    allowed_roles = VOICE_ROLE_CAPABILITIES.get(voice, set())
    safe_role = role if role in allowed_roles else "neutral"
    if role and role != safe_role:
        _log.warning("Role %r not supported for voice %r, falling back to neutral", role, voice)

    hints = [
        {"voice": voice},
        {"role": safe_role},
        {"speed": speed},
        {"pitchShift": int(pitch_shift)},
    ]
    audio_type = (container or settings.audio_container or "MP3").strip().upper()
    if audio_type not in {"MP3", "WAV", "OGG_OPUS"}:
        audio_type = "MP3"

    payload = {
        "text": text,
        "outputAudioSpec": {"containerAudio": {"containerAudioType": audio_type}},
        "hints": hints,
        "loudnessNormalizationType": "LUFS",
    }
    return payload


async def synthesize_v3(
    text: str,
    voice: str,
    role: str,
    speed: float,
    pitch_shift: int,
    container: str | None = None,
) -> bytes:
    """Синтезирует один фрагмент через v3 REST API."""
    validate_config()
    _log.info("Synthesizing chunk of size %d", len(text))
    headers = _auth_headers()
    text = clean_text(text)
    if re.search(r"<\s*speak", text, flags=re.IGNORECASE):
        text = re.sub(r"<\s*speak[^>]*>|<\s*/\s*speak\s*>", " ", text, flags=re.IGNORECASE)

    payload = _build_speechkit_payload(text, voice, role, speed, pitch_shift, container=container)

    try:
        _log.info(
            "Calling SpeechKit v3: voice=%s role=%s speed=%s pitchShift=%s",
            voice,
            payload["hints"][1]["role"],
            speed,
            int(pitch_shift),
        )
        audio = await _request_speechkit_audio(headers, payload)
        _log.info("Extracted %d bytes from SpeechKit response", len(audio))
        return audio
    except Exception as exc:
        details = _describe_exception(exc)
        _log.exception("SpeechKit v3 synthesis failed: %s", details)
        raise RuntimeError(f"SpeechKit v3 synthesis failed: {details}") from exc

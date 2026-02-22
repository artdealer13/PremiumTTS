"""SaluteSpeech (Sber) TTS client - fully async with httpx."""

import asyncio
import base64
import time
import uuid
from typing import Optional

import httpx
from loguru import logger
from tenacity import (
    AsyncRetrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .exceptions import SynthesisError
from .settings import settings


class SberNoKeyError(SynthesisError):
    http_status = 503

    def __init__(self):
        super().__init__(
            "Нет ключей SaluteSpeech (Sber). "
            "Укажите SBER_CLIENT_ID и SBER_CLIENT_SECRET в .env"
        )


class SberAuthError(SynthesisError):
    http_status = 401

    def __init__(self, message: str = "Ошибка авторизации SaluteSpeech (Sber)"):
        super().__init__(message)


class SberRateLimitError(SynthesisError):
    http_status = 429

    def __init__(self):
        super().__init__("Превышен лимит запросов SaluteSpeech (Sber). Попробуйте позже.")


class SberServerError(SynthesisError):
    http_status = 502

    def __init__(self, status_code: int, message: str = ""):
        super().__init__(f"Ошибка сервера SaluteSpeech ({status_code}). {message}".strip())


class NoKeySberClient:
    """Stub client when Sber credentials are missing."""

    async def get_iam_token(self) -> str:
        raise SberNoKeyError()

    async def synthesize(self, *args, **kwargs) -> bytes:
        raise SberNoKeyError()

    async def synthesize_with_retry(self, *args, **kwargs) -> bytes:
        raise SberNoKeyError()

    async def close(self) -> None:
        pass


class SberClient:
    """Client for SaluteSpeech (Sber) TTS API."""

    def __init__(self):
        self.oauth_url = settings.sber_oauth_url
        self.tts_url = settings.sber_tts_url
        self.client_id = settings.sber_client_id
        self.client_secret = settings.sber_client_secret
        self.scope = settings.sber_scope

        self._access_token: Optional[str] = None
        self._token_expires_monotonic = 0.0
        self._token_lock = asyncio.Lock()

        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(60.0, connect=10.0),
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
            follow_redirects=True,
        )

    async def get_iam_token(self) -> str:
        """Compatibility method used by pipeline; returns Sber OAuth access token."""
        return await self._get_access_token()

    async def _get_access_token(self) -> str:
        if not self.client_id or not self.client_secret:
            raise SberNoKeyError()

        now = time.monotonic()
        if self._access_token and now < self._token_expires_monotonic:
            return self._access_token

        async with self._token_lock:
            now = time.monotonic()
            if self._access_token and now < self._token_expires_monotonic:
                return self._access_token

            credentials = f"{self.client_id}:{self.client_secret}".encode("utf-8")
            auth_header = base64.b64encode(credentials).decode("utf-8")

            headers = {
                "Authorization": f"Basic {auth_header}",
                "RqUID": str(uuid.uuid4()),
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            }
            data = {
                "grant_type": "client_credentials",
                "scope": self.scope,
            }

            try:
                response = await self.client.post(self.oauth_url, headers=headers, data=data)
                if response.status_code != 200:
                    text = response.text[:300]
                    if response.status_code in (401, 403):
                        raise SberAuthError(
                            f"OAuth ошибка SaluteSpeech: {response.status_code}. Проверьте SBER_CLIENT_ID/SBER_CLIENT_SECRET"
                        )
                    if response.status_code == 429:
                        raise SberRateLimitError()
                    if 500 <= response.status_code < 600:
                        raise SberServerError(response.status_code, text)
                    raise SynthesisError(
                        f"OAuth SaluteSpeech вернул {response.status_code}: {text}"
                    )

                payload = response.json()
                token = payload.get("access_token")
                if not token:
                    raise SynthesisError("OAuth SaluteSpeech: в ответе нет access_token")

                expires_in = int(payload.get("expires_in", 1800))
                self._access_token = token
                self._token_expires_monotonic = time.monotonic() + max(60, expires_in - 60)
                logger.info("SaluteSpeech OAuth token refreshed")
                return token
            except httpx.TimeoutException as exc:
                raise SynthesisError("Таймаут OAuth SaluteSpeech") from exc
            except httpx.RequestError as exc:
                raise SynthesisError(f"Ошибка сети OAuth SaluteSpeech: {exc}") from exc

    @staticmethod
    def _map_format(format_name: str) -> str:
        mapping = {
            "mp3": "mp3",
            "oggopus": "oggopus",
            "lpcm": "pcm16",
        }
        return mapping.get((format_name or "").lower(), "mp3")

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
        max_retries: int = 3,
    ) -> bytes:
        retryer = AsyncRetrying(
            stop=stop_after_attempt(max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception_type((SberServerError, SynthesisError)),
            before_sleep=before_sleep_log(logger, "WARNING"),
            reraise=True,
        )

        async for attempt in retryer:
            with attempt:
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
                )

        raise SynthesisError("Синтез SaluteSpeech завершился ошибкой после повторов")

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
    ) -> bytes:
        token = iam_token or await self._get_access_token()

        payload = {
            "text": text,
            "voice": voice,
            "lang": language,
            "audio_format": self._map_format(format),
            "sample_rate_hertz": int(sample_rate),
            "speed": float(speed),
            "emotion": emotion,
        }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "audio/mpeg,application/octet-stream",
        }

        try:
            response = await self.client.post(self.tts_url, headers=headers, json=payload)
            if response.status_code != 200:
                text_resp = response.text[:300]
                if response.status_code in (401, 403):
                    raise SberAuthError(
                        f"SaluteSpeech авторизация: {response.status_code}. Проверьте токен/доступ."
                    )
                if response.status_code == 429:
                    raise SberRateLimitError()
                if 500 <= response.status_code < 600:
                    raise SberServerError(response.status_code, text_resp)
                raise SynthesisError(
                    f"SaluteSpeech API вернул {response.status_code}: {text_resp}"
                )

            if not response.content:
                raise SynthesisError("SaluteSpeech вернул пустой аудио-ответ")

            return response.content
        except httpx.TimeoutException as exc:
            raise SynthesisError("Таймаут SaluteSpeech API") from exc
        except httpx.RequestError as exc:
            raise SynthesisError(f"Ошибка сети SaluteSpeech API: {exc}") from exc

    async def close(self) -> None:
        await self.client.aclose()

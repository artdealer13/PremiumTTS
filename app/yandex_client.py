"""Yandex SpeechKit API client - FULLY ASYNC with httpx"""

import asyncio
import os
import time
import jwt
from typing import Dict, Any
import httpx

from loguru import logger
from tenacity import (
    AsyncRetrying,
    stop_after_attempt,
    wait_exponential,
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
from .circuit_breaker import CircuitBreaker
from .settings import settings

NO_KEY_MESSAGE = (
    "Нет ключа Yandex. Добавьте service_account_key.json в папку проекта. "
    "Инструкция: YANDEX_KEY_PROMPT.md (скопируй промпт в Yandex GPT / ChatGPT)."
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

    async def close(self) -> None:
        pass

    async def __aenter__(self) -> "NoKeyYandexClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()


class YandexClient:
    """Client for Yandex SpeechKit TTS API - Fully async"""

    IAM_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
    TTS_URL = "https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize"

    _ALLOWED_API_KEY_AUTH_TYPES = {"Bearer", "Api-Key"}

    def __init__(
        self,
        service_account: Dict[str, Any],
        circuit_failure_threshold: int = 5,
        circuit_recovery_timeout_seconds: int = 30,
    ):
        self.service_account = service_account
        self._iam_token = None
        self._token_expires_monotonic = 0.0
        # asyncio.Lock is safe to create here in Python 3.8+ (loop binding deferred to first use)
        self._token_lock = asyncio.Lock()
        self._breaker = CircuitBreaker(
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

        logger.warning(
            f"Unsupported YANDEX_API_KEY_HEADER='{auth_type}', fallback to 'Bearer'"
        )
        return "Bearer"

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
        """Synthesize text to speech with automatic retry.

        Retries automatically on transient failures (timeout, server errors 5xx)
        using exponential backoff (1s, 2s, 4s...) up to max_retries.

        Does NOT retry on permanent errors (401/403 auth, 429 rate limit).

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
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type((YandexTimeoutError, YandexServerError)),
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
                )

        raise YandexAPIError("Synthesis failed after retries")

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
        """Synthesize text to speech - FULLY ASYNC.

        По док. Yandex: при сервисном аккаунте folderId НЕ передаём.
        Альтернатива: YANDEX_API_KEY — использовать Api-Key вместо IAM (если 401 с IAM).
        """
        logger.info(
            f"Synthesize: text_len={len(text)}, voice={voice}, lang={language}, "
            f"format={format}, speed={speed}, emotion={emotion}"
        )
        logger.debug(f"IAM token: {iam_token[:20] if iam_token else 'None'}...")

        # Build common data dict
        data = {
            "text": text,
            "lang": language,
            "voice": voice,
            "format": format,
            "sampleRateHertz": sample_rate,
            "speed": speed,
            "emotion": emotion,
        }

        api_key = settings.yandex_api_key
        if api_key:
            # API key auth mode
            auth_type = self._resolve_api_key_auth_type(
                os.environ.get("YANDEX_API_KEY_HEADER", "Bearer")
            )
            auth_val = f"{auth_type} {api_key}"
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
            response = await self.client.post(
                self.TTS_URL,
                headers=headers,
                data=data,
                timeout=60.0,  # Longer timeout for synthesis
            )

            # Handle HTTP errors with specific exceptions
            if response.status_code != 200:
                error_msg = response.text[:200] if response.text else "Unknown error"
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
            logger.error("TTS synthesis timeout")
            self._breaker.record_failure()
            raise YandexTimeoutError()
        except httpx.RequestError as e:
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

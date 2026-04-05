"""Yandex SpeechKit API client - FULLY ASYNC with httpx"""

import asyncio
import re
import os
import time
import uuid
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
from .voice_roles import VOICE_ROLE_CAPABILITIES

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
    _VOICE_ROLE_CAPABILITIES = VOICE_ROLE_CAPABILITIES

    @classmethod
    def _alternate_api_key_auth_type(cls, auth_type: str) -> str:
        """Return alternate API key auth type for one-shot 401 fallback."""
        return "Api-Key" if auth_type == "Bearer" else "Bearer"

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

        logger.warning(f"Unsupported YANDEX_API_KEY_HEADER='{auth_type}', fallback to 'Bearer'")
        return "Bearer"

    @staticmethod
    def _response_text(response: httpx.Response, max_len: int = 500) -> str:
        raw_text = getattr(response, "text", "")
        if not isinstance(raw_text, str):
            raw_text = str(raw_text)
        return raw_text[:max_len]

    @staticmethod
    def _build_ssml(text: str) -> str:
        """Convert plain text to simple SSML with natural pauses.

        If input already looks like a full <speak>...</speak> document,
        return it unchanged.
        """
        source = (text or "").strip()
        if re.match(r"^\s*<speak[\s>].*</speak>\s*$", source, flags=re.IGNORECASE | re.DOTALL):
            return source

        import html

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

        preferred_order = ("neutral", "cheerful", "friendly", "strict", "good", "whisper")
        for role in preferred_order:
            if role in available_roles:
                return role

        return sorted(available_roles)[0]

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
        pitch_shift: int,
    ) -> bytes:
        hints = [{"voice": voice}, {"speed": float(speed)}]
        if role:
            hints.append({"role": role})
        if pitch_shift != 0:
            hints.append({"pitchShift": int(pitch_shift)})

        body: Dict[str, Any] = {
            "outputAudioSpec": self._build_v3_audio_spec(format, sample_rate),
            "hints": hints,
            "loudnessNormalizationType": "MAX_PEAK",
        }
        if use_ssml:
            body["ssml"] = self._build_ssml(text)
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

        response = await self.client.post(
            self.TTS_URL_V3,
            headers=headers,
            json=body,
            timeout=60.0,
        )

        error_text = self._response_text(response)
        if (
            response.status_code == 400
            and role
            and any(marker in error_text.lower() for marker in self._ROLE_UNSUPPORTED_MARKERS)
        ):
            body_without_role = dict(body)
            body_without_role["hints"] = [h for h in hints if "role" not in h]
            logger.warning("TTS v3 rejected role '{}', retrying once without role", role)
            response = await self.client.post(
                self.TTS_URL_V3,
                headers=headers,
                json=body_without_role,
                timeout=60.0,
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
                    style=style,
                    use_ssml=use_ssml,
                    pitch_shift=pitch_shift,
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
        style: str = "default",
        use_ssml: bool = False,
        pitch_shift: int = 0,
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

        effective_emotion = (emotion or "neutral").strip().lower()
        effective_role = ""
        normalized_voice = (voice or "").strip().lower()
        if normalized_voice not in self._V1_EMOTION_SUPPORTED_VOICES:
            if style and style != "default":
                effective_role = style
            else:
                effective_role = self._pick_role_from_emotion(voice, effective_emotion)
                if not effective_role:
                    effective_role = self._pick_default_role_for_voice(voice)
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
        if use_ssml:
            data["ssml"] = self._build_ssml(text)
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
                        use_ssml=use_ssml,
                        pitch_shift=pitch_shift,
                    )
                    self._breaker.record_success()
                    return v3_audio
                except YandexServerError as v3_server_error:
                    if v3_server_error.user_message and any(
                        marker in (v3_server_error.user_message or "") for marker in ("404", "503")
                    ):
                        logger.warning(
                            "TTS v3 unavailable ({}), fallback to v1",
                            v3_server_error.user_message,
                        )
                    elif "404" in str(v3_server_error) or "503" in str(v3_server_error):
                        logger.warning("TTS v3 unavailable, fallback to v1")
                    else:
                        raise
                except YandexAPIError as v3_error:
                    v3_err_text = str(v3_error).lower()
                    if "404" in v3_err_text or "503" in v3_err_text:
                        logger.warning("TTS v3 unavailable, fallback to v1")
                    else:
                        raise

            response = await self.client.post(
                self.TTS_URL,
                headers=headers,
                data=data,
                timeout=60.0,  # Longer timeout for synthesis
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
                    timeout=60.0,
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
                neutral_data = dict(data)
                neutral_data["emotion"] = "neutral"
                logger.warning(
                    "TTS API rejected emotion '{}', retrying once with neutral emotion",
                    emotion,
                )
                neutral_response = await self.client.post(
                    self.TTS_URL,
                    headers=headers,
                    data=neutral_data,
                    timeout=60.0,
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
                role_data = dict(data)
                dropped_role = role_data.pop("role", None)
                logger.warning(
                    "TTS API rejected role/style '{}', retrying once without role",
                    dropped_role,
                )
                role_response = await self.client.post(
                    self.TTS_URL,
                    headers=headers,
                    data=role_data,
                    timeout=60.0,
                )
                if role_response.status_code == 200 and role_response.content:
                    logger.info("TTS role/style fallback succeeded without role")
                    self._breaker.record_success()
                    return role_response.content
                response = role_response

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

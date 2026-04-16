from __future__ import annotations

import asyncio
import inspect
import time
from typing import Any, Optional

from .. import yandex_client as yandex_client_module
from .base import TTSProvider


AdvancedSSMLBuilder = yandex_client_module.AdvancedSSMLBuilder
YandexRetryPolicy = yandex_client_module.YandexRetryPolicy
_SimpleCircuitBreaker = yandex_client_module._SimpleCircuitBreaker


class YandexProvider(TTSProvider):
    provider_name = "yandex"
    _NATURALNESS_LONG_TEXT_THRESHOLD_WORDS = (
        yandex_client_module.YandexClient._NATURALNESS_LONG_TEXT_THRESHOLD_WORDS
    )
    _NATURALNESS_PITCH_JITTER_MIN = yandex_client_module.YandexClient._NATURALNESS_PITCH_JITTER_MIN
    _NATURALNESS_PITCH_JITTER_MAX = yandex_client_module.YandexClient._NATURALNESS_PITCH_JITTER_MAX

    def __init__(self, service_account: Optional[dict[str, Any]] = None):
        client_cls = (
            yandex_client_module.YandexClient
            if service_account or yandex_client_module.settings.yandex_api_key
            else yandex_client_module.NoKeyYandexClient
        )
        self.client = (
            client_cls(
                service_account or {"folder_id": yandex_client_module.settings.yandex_folder_id}
            )
            if client_cls is yandex_client_module.YandexClient
            else client_cls()
        )
        self._token_lock = asyncio.Lock()
        self._iam_token: Optional[str] = None
        self._token_expires_monotonic = 0.0
        self._retry_policy = YandexRetryPolicy()
        self._breaker = _SimpleCircuitBreaker()
        self._ssml_builder = AdvancedSSMLBuilder()

    def __getattr__(self, item: str) -> Any:
        return getattr(self.client, item)

    @staticmethod
    async def _maybe_await(value: Any) -> Any:
        if inspect.isawaitable(value):
            return await value
        return value

    @property
    def needs_access_token(self) -> bool:
        return not bool(yandex_client_module.settings.yandex_api_key)

    async def get_iam_token(self) -> str:
        if not self.needs_access_token:
            return ""

        now_mono = time.monotonic()
        if self._iam_token and now_mono < self._token_expires_monotonic:
            return self._iam_token

        async with self._token_lock:
            now_mono = time.monotonic()
            if self._iam_token and now_mono < self._token_expires_monotonic:
                return self._iam_token

            token = await self._maybe_await(self.client.get_iam_token())
            self._iam_token = token
            # Provider-level cache mirrors IAM token lifecycle and avoids duplicate refreshes.
            self._token_expires_monotonic = time.monotonic() + 39600
            return token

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
        **kwargs: Any,
    ) -> bytes:
        ultra_intensity = kwargs.pop(
            "ultra_intensity", yandex_client_module.settings.ultra_intensity
        )
        self._breaker.allow_request()
        return await self._maybe_await(
            self.client.synthesize(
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
                ultra_intensity=ultra_intensity,
                **kwargs,
            )
        )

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
        request_id: Optional[str] = None,
        session_id: Optional[str] = None,
        max_transport_retries: int = 3,
        allow_quality_degradation: bool = True,
        **kwargs: Any,
    ) -> bytes:
        ultra_intensity = kwargs.pop(
            "ultra_intensity", yandex_client_module.settings.ultra_intensity
        )
        if not isinstance(self.client, yandex_client_module.YandexClient):
            return await self._maybe_await(
                self.client.synthesize_with_retry(
                    text,
                    voice,
                    language,
                    format,
                    sample_rate,
                    folder_id,
                    iam_token,
                    speed,
                    emotion,
                    style,
                    use_ssml,
                    pitch_shift,
                    volume,
                )
            )

        attempts = max(1, max_transport_retries)
        self._retry_policy.max_attempts = attempts

        class _RetryState:
            def __init__(self, attempt_number: int):
                self.attempt_number = attempt_number

        last_error: Optional[Exception] = None
        for attempt in range(1, attempts + 1):
            try:
                audio = await self.synthesize(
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
                    request_id=request_id,
                    session_id=session_id,
                    allow_quality_degradation=allow_quality_degradation,
                    ultra_intensity=ultra_intensity,
                    **kwargs,
                )
                self._breaker.record_success()
                return audio
            except Exception as exc:  # pragma: no cover - exercised by integration checks
                last_error = exc
                self._breaker.record_failure()
                if attempt >= attempts or not self._retry_policy.is_retryable_exception(exc):
                    raise
                backoff = self._retry_policy.compute_backoff_seconds(_RetryState(attempt))
                await asyncio.sleep(backoff)

        if last_error is not None:
            raise last_error
        raise RuntimeError("Retry flow ended without result")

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
        max_transport_retries: int = 3,
        allow_quality_degradation: bool = True,
        **kwargs: Any,
    ) -> bytes:
        ultra_intensity = kwargs.pop(
            "ultra_intensity", yandex_client_module.settings.ultra_intensity
        )
        if not self._breaker.allow_request():
            raise yandex_client_module.YandexAPIError("Circuit breaker is open")

        return await self.synthesize_with_retry(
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
            request_id=request_id,
            session_id=session_id,
            max_transport_retries=max_transport_retries,
            allow_quality_degradation=allow_quality_degradation,
            ultra_intensity=ultra_intensity,
            **kwargs,
        )

    async def close(self) -> None:
        await self._maybe_await(self.client.close())

    def pop_degradation_reasons(self, request_id: str) -> list[str]:
        if hasattr(type(self.client), "pop_degradation_reasons"):
            return self.client.pop_degradation_reasons(request_id)
        return []

    @staticmethod
    def _build_v3_audio_spec(format: str, sample_rate: str) -> dict[str, Any]:
        return yandex_client_module.YandexClient._build_v3_audio_spec(format, sample_rate)

    def _build_ssml(
        self,
        text: str,
        mode: Optional[str] = None,
        ultra_intensity: Optional[str] = None,
    ) -> str:
        mode_key = mode or self._infer_ssml_mode(text)
        resolved_intensity = self._resolve_ultra_intensity(ultra_intensity)
        if yandex_client_module.settings.YANDEX_ENHANCED_NATURALNESS and ultra_intensity is None:
            resolved_intensity = "soft"
        ssml = self._ssml_builder.build(text, mode=mode_key, intensity=resolved_intensity)
        if yandex_client_module.settings.YANDEX_ENHANCED_NATURALNESS:
            ssml = self._apply_naturalness_ssml_tuning(text=text, ssml=ssml)
        return ssml

    def _resolve_quality_profile(
        self,
        text: str,
        voice: str,
        style: str | None,
        speed: str | None,
        pitch_shift: int | None,
    ) -> tuple[str, int, str | None, bool]:
        return self.client._resolve_quality_profile(text, voice, style, speed, pitch_shift)

    def _apply_naturalness_pitch_jitter(self, *, text: str, pitch_shift: int) -> int:
        return self.client._apply_naturalness_pitch_jitter(text=text, pitch_shift=pitch_shift)

    @classmethod
    def _get_naturalness_role_candidates(cls, voice: str) -> tuple[str, ...]:
        return yandex_client_module.YandexClient._get_naturalness_role_candidates(voice)

    @staticmethod
    def _infer_ssml_mode(text: str) -> str:
        return yandex_client_module.YandexClient._infer_ssml_mode(text)

    @staticmethod
    def _resolve_ultra_intensity(ultra_intensity: Optional[str]) -> str:
        return yandex_client_module.YandexClient._resolve_ultra_intensity(ultra_intensity)

    @staticmethod
    def _count_words(text: str) -> int:
        return yandex_client_module.YandexClient._count_words(text)

    def _has_long_sentence(self, text: str) -> bool:
        return yandex_client_module.YandexClient._has_long_sentence(self, text)

    def _apply_naturalness_ssml_tuning(self, *, text: str, ssml: str) -> str:
        return yandex_client_module.YandexClient._apply_naturalness_ssml_tuning(
            self,
            text=text,
            ssml=ssml,
        )

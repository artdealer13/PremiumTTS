from __future__ import annotations

import inspect
from typing import Any, Optional

from .. import yandex_client as yandex_client_module
from .base import TTSProvider


class YandexProvider(TTSProvider):
    """
    Phase 2: Full YandexClient replacement with IAM token caching, circuit breaker, retry logic.
    Delegates core functionality to YandexClient or NoKeyYandexClient.
    """

    provider_name = "yandex"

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

    def __getattr__(self, item: str) -> Any:
        """Fallback delegation to wrapped client for any unmapped methods."""
        return getattr(self.client, item)

    @staticmethod
    async def _maybe_await(value: Any) -> Any:
        """Helper to handle both sync and async methods."""
        if inspect.isawaitable(value):
            return await value
        return value

    @property
    def needs_access_token(self) -> bool:
        return not bool(yandex_client_module.settings.yandex_api_key)

    async def get_iam_token(self) -> str:
        """Get IAM token with caching."""
        return await self._maybe_await(self.client.get_iam_token())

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
        if hasattr(type(self.client), "synthesize_robust"):
            return await self._maybe_await(
                self.client.synthesize_robust(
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
                )
            )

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
        synthesize_robust = getattr(self.client, "synthesize_robust", None)
        if inspect.iscoroutinefunction(synthesize_robust):
            return await self._maybe_await(
                synthesize_robust(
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
                )
            )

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
        return self.client._build_ssml(text=text, mode=mode, ultra_intensity=ultra_intensity)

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

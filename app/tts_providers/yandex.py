from __future__ import annotations

from typing import Any, Optional

from .. import yandex_client as yandex_client_module
from .base import TTSProvider


class YandexProvider(TTSProvider):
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

    @property
    def needs_access_token(self) -> bool:
        return not bool(yandex_client_module.settings.yandex_api_key)

    async def get_iam_token(self) -> str:
        return await self.client.get_iam_token()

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
        return await self.client.synthesize(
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
            return await self.client.synthesize_robust(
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

        return await self.client.synthesize_with_retry(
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

    async def close(self) -> None:
        await self.client.close()

    def pop_degradation_reasons(self, request_id: str) -> list[str]:
        if hasattr(type(self.client), "pop_degradation_reasons"):
            return self.client.pop_degradation_reasons(request_id)
        return []

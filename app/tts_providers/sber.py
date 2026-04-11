from __future__ import annotations

from typing import Any, Optional

from .. import sber_client as sber_client_module
from .base import TTSProvider


class SberSaluteProvider(TTSProvider):
    provider_name = "sber"

    def __init__(self):
        client_cls = (
            sber_client_module.SberClient
            if sber_client_module.settings.sber_client_id and sber_client_module.settings.sber_client_secret
            else sber_client_module.NoKeySberClient
        )
        self.client = client_cls()

    @property
    def needs_access_token(self) -> bool:
        return True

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
        **kwargs: Any,
    ) -> bytes:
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
        request_id: Optional[str] = None,
        session_id: Optional[str] = None,
        max_transport_retries: int = 3,
        allow_quality_degradation: bool = True,
        **kwargs: Any,
    ) -> bytes:
        return await self.client.synthesize_with_retry(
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

    async def close(self) -> None:
        await self.client.close()

    def pop_degradation_reasons(self, request_id: str) -> list[str]:
        return []

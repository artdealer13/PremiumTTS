from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional


class TTSProvider(ABC):
    provider_name: str = "base"

    @property
    def name(self) -> str:
        return self.provider_name

    @property
    def needs_access_token(self) -> bool:
        return True

    @abstractmethod
    async def get_iam_token(self) -> str:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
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
        **kwargs: Any,
    ) -> bytes:
        raise NotImplementedError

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
    ) -> bytes:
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
        )

    @abstractmethod
    async def close(self) -> None:
        raise NotImplementedError

    def pop_degradation_reasons(self, request_id: str) -> list[str]:
        return []

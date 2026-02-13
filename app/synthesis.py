"""
Конвейер синтеза — чистая бизнес-логика.
Валидация → сегменты → синтез → склейка → сохранение.
Без HTTP, без FastAPI. Типизированные исключения.
"""
import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Tuple

from .constants import (
    TEXT_MAX_LENGTH,
    SEGMENT_LIMIT_MIXED,
    VALID_FORMATS,
    VALID_SAMPLE_RATES,
    SYNTHESIS_BATCH_SIZE,
)
from .exceptions import ValidationError, YandexAuthError, YandexAPIError, SynthesisError
from .language_detector import LanguageDetector
from .voice_manager import VoiceManager
from .text_processor import split_text

logger = logging.getLogger(__name__)


class SynthesisPipeline:
    """
    Конвейер синтеза речи. Один вход → один выход.
    Зависимости передаются извне — легко мокать в тестах.
    """

    def __init__(
        self,
        yandex_client,
        audio_processor,
        voice_manager: VoiceManager,
        language_detector: LanguageDetector,
        audio_dir: Path,
        folder_id: str = "",
    ):
        self.yandex_client = yandex_client
        self.audio_processor = audio_processor
        self.voice_manager = voice_manager
        self.language_detector = language_detector
        self.audio_dir = audio_dir
        self._folder_id = folder_id

    def _validate(
        self,
        text: str,
        voice: str,
        voice_ru: str,
        voice_en: str,
        format: str,
        sample_rate: str,
        language: str,
    ) -> None:
        """Валидация входных данных. Raises ValidationError."""
        if not text or not text.strip():
            raise ValidationError("Text cannot be empty.")
        if len(text) > TEXT_MAX_LENGTH:
            raise ValidationError(f"Text too long. Maximum {TEXT_MAX_LENGTH:,} characters.")
        if format not in VALID_FORMATS:
            raise ValidationError(f"Invalid format. Must be one of: {', '.join(VALID_FORMATS)}")
        if sample_rate not in VALID_SAMPLE_RATES:
            raise ValidationError(f"Invalid sample rate. Must be one of: {', '.join(VALID_SAMPLE_RATES)}")
        if language == "mixed":
            if not voice_ru:
                raise ValidationError("Голос для русского обязателен в режиме микс.")
        elif not voice:
            raise ValidationError("Voice is required.")

    def _prepare_segments(
        self,
        text: str,
        language: str,
        voice_ru: str,
        voice_en: str,
    ) -> List[Dict[str, Any]]:
        """Подготовка сегментов. Mixed: детекция. Иначе: разбивка по длине."""
        if language == "mixed":
            segments = self.language_detector.detect_segments(text)
            if len(segments) > SEGMENT_LIMIT_MIXED:
                raise ValidationError(
                    f"Слишком много переключений языков (лимит {SEGMENT_LIMIT_MIXED} сегментов). "
                    "Упростите текст или сократите микс."
                )
            ru_count = sum(1 for s in segments if s["language"] == "ru-RU")
            en_count = sum(1 for s in segments if s["language"] == "en-US")
            logger.info(f"Detected {len(segments)} segments: {ru_count} RU, {en_count} EN")
        else:
            chunks = split_text(text)
            segments = [{"text": chunk, "language": language} for chunk in chunks]
        return segments

    async def _synthesize_segments(
        self,
        segments: List[Dict[str, Any]],
        voice: str,
        voice_ru: str,
        voice_en: str,
        format: str,
        sample_rate: str,
        language: str,
        iam_token: str,
        folder_id: str,
    ) -> Tuple[List[bytes], List[str]]:
        """Синтез сегментов батчами. Returns (audio_chunks, errors)."""
        batch_size = SYNTHESIS_BATCH_SIZE if len(segments) > 10 else len(segments)
        audio_chunks: List[bytes] = []
        errors: List[str] = []

        for start in range(0, len(segments), batch_size):
            batch = segments[start : start + batch_size]
            tasks = []
            for seg in batch:
                seg_voice = (
                    voice_ru if seg["language"] == "ru-RU" else voice_en
                    if language == "mixed"
                    else voice
                )
                tasks.append(
                    self.yandex_client.synthesize_with_retry(
                        seg["text"],
                        seg_voice,
                        seg["language"],
                        format if format != "oggopus" else "oggopus",
                        sample_rate,
                        folder_id,
                        iam_token,
                    )
                )
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for i, res in enumerate(results):
                if isinstance(res, Exception):
                    msg = str(res)
                    logger.error(f"Synthesis failed for segment '{batch[i]['text'][:50]}...': {msg}")
                    errors.append(msg)
                elif res and len(res) > 0:
                    audio_chunks.append(res)
                else:
                    logger.warning(f"Empty audio chunk for segment {i}")

        return audio_chunks, errors

    def _map_errors_to_exception(self, errors: List[str]) -> None:
        """Преобразует список ошибок в типизированное исключение."""
        if not errors:
            return
        first = (errors[0] or "").lower()
        if "401" in first or "unauthorized" in first or "permissiondenied" in first:
            raise YandexAuthError()
        if "tts api error" in first:
            raise YandexAPIError(errors[0])
        raise SynthesisError(
            "Synthesis failed - no audio chunks generated. "
            "Проверьте ключ/права Yandex и выбранные голоса."
        )

    async def run(
        self,
        text: str,
        voice: str,
        voice_ru: str,
        voice_en: str,
        format: str,
        sample_rate: str,
        language: str,
    ) -> Tuple[Path, str]:
        """
        Выполнить синтез. Возвращает (путь_к_файлу, имя_файла).
        Raises: ValidationError, YandexAuthError, YandexAPIError, SynthesisError.
        """
        self._validate(text, voice, voice_ru, voice_en, format, sample_rate, language)

        if language == "mixed":
            voice_ru = self.voice_manager.get_voice_for_language(voice_ru, "ru-RU")
            voice_en = self.voice_manager.get_voice_for_language(voice_en, "en-US")

        import os
        api_key = os.environ.get("YANDEX_API_KEY", "").strip()
        iam_token = "" if api_key else await self.yandex_client.get_iam_token()
        folder_id = self._folder_id or ""

        segments = self._prepare_segments(text, language, voice_ru, voice_en)
        audio_chunks, errors = await self._synthesize_segments(
            segments, voice, voice_ru, voice_en, format, sample_rate, language, iam_token, folder_id
        )

        if not audio_chunks:
            self._map_errors_to_exception(errors)

        if len(audio_chunks) != len(segments):
            logger.warning(f"Only {len(audio_chunks)}/{len(segments)} segments synthesized")

        if len(audio_chunks) == 1:
            final_audio = audio_chunks[0]
        else:
            try:
                final_audio = await self.audio_processor.combine_chunks(
                    audio_chunks, format, len(segments)
                )
            except Exception as e:
                logger.error(f"Audio combination failed: {e}")
                raise SynthesisError(f"Failed to combine audio chunks: {e}") from e

        ext = {"mp3": "mp3", "oggopus": "ogg", "lpcm": "wav"}.get(format, "mp3")
        prefix = "MIXED" if language == "mixed" else ("RU" if language == "ru-RU" else "EN")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = f"{prefix}_{voice}_{ts}"
        filename = f"{base}.{ext}"
        path = self.audio_dir / filename
        n = 1
        while path.exists():
            filename = f"{base}_{n}.{ext}"
            path = self.audio_dir / filename
            n += 1
            if n > 1000:
                raise SynthesisError("Too many duplicate files")

        path.write_bytes(final_audio)
        logger.info(f"Saved {filename} ({len(final_audio) / 1024 / 1024:.1f} MB)")
        return path, filename

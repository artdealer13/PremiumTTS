"""
Конвейер синтеза — чистая бизнес-логика.
Валидация → сегменты → синтез → склейка → сохранение.
Без HTTP, без FastAPI. Типизированные исключения.
"""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Tuple

from loguru import logger

from .constants import (
    TEXT_MAX_LENGTH,
    VALID_FORMATS,
    VALID_SAMPLE_RATES,
    SYNTHESIS_BATCH_SIZE,
)
from .exceptions import ValidationError, YandexAuthError, YandexAPIError, SynthesisError
from .language_detector import LanguageDetector
from .voice_manager import VoiceManager
from .text_processor import split_text
from .text_sanitizer import TextSanitizer
from .settings import settings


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
        self.text_sanitizer = TextSanitizer()  # Input validation and sanitization

    def _validate(
        self,
        text: str,
        voice: str,
        voice_ru: str,
        voice_en: str,
        format: str,
        sample_rate: str,
        language: str,
        speed: str,
        emotion: str,
    ) -> str:
        """Валидация и санитизация входных данных. Returns sanitized text."""
        if language not in ("ru-RU", "en-US", "mixed"):
            raise ValidationError(
                "Неподдерживаемый язык. Используйте ru-RU, en-US или mixed."
            )

        # Sanitize and validate text (includes length check)
        sanitized_text = self.text_sanitizer.sanitize(text, max_length=TEXT_MAX_LENGTH)
        logger.debug(f"Text sanitized: {len(text)} → {len(sanitized_text)} chars")

        # Validate format and sample rate
        self.text_sanitizer.validate_format(format, list(VALID_FORMATS))
        self.text_sanitizer.validate_sample_rate(sample_rate, list(VALID_SAMPLE_RATES))

        # Validate speech parameters
        try:
            speed_value = float(speed)
        except (TypeError, ValueError):
            raise ValidationError("Неподдерживаемая скорость речи. Допустимо: от 0.1 до 3.0")

        if not 0.1 <= speed_value <= 3.0:
            raise ValidationError("Неподдерживаемая скорость речи. Допустимо: от 0.1 до 3.0")

        allowed_emotions = {"neutral", "good", "evil"}
        if not emotion or str(emotion).strip().lower() not in allowed_emotions:
            raise ValidationError(
                "Неподдерживаемая эмоция. Используйте: neutral, good или evil"
            )

        # Validate voice parameters
        if language == "mixed":
            if not voice_ru:
                raise ValidationError("Голос для русского обязателен в режиме микс.")
            # Note: Voice validation done by VoiceManager, not here
            if voice_en:  # Optional in mixed mode
                pass  # Will be validated by VoiceManager
        elif not voice:
            raise ValidationError("Voice is required.")

        return sanitized_text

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
            if len(segments) > settings.mixed_segment_limit:
                raise ValidationError(
                    f"Слишком много переключений языков (лимит {settings.mixed_segment_limit} сегментов). "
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
        speed: str,
        emotion: str,
    ) -> Tuple[List[bytes], List[str], List[Dict[str, Any]]]:
        """Синтез сегментов батчами. Returns (audio_chunks, errors, timed_segments)."""
        batch_size = SYNTHESIS_BATCH_SIZE if len(segments) > 10 else len(segments)
        audio_chunks: List[bytes] = []
        errors: List[str] = []
        timed_segments: List[Dict[str, Any]] = []
        current_time_ms = 0
        pause_ms = 100 if len(segments) > 10 else 50

        for start in range(0, len(segments), batch_size):
            batch = segments[start : start + batch_size]
            tasks = []
            for seg in batch:
                seg_voice = (
                    voice_ru
                    if seg["language"] == "ru-RU"
                    else voice_en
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
                        speed,
                        emotion,
                    )
                )
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for i, res in enumerate(results):
                if isinstance(res, Exception):
                    msg = str(res)
                    logger.error(
                        f"Synthesis failed for segment '{batch[i]['text'][:50]}...': {msg}"
                    )
                    errors.append(msg)
                elif res and len(res) > 0:
                    audio_chunks.append(res)
                    # Calculate duration
                    duration_ms = await self.audio_processor.get_chunk_duration_ms_async(
                        res, format
                    )
                    end_time_ms = current_time_ms + duration_ms
                    timed_segments.append({
                        "text": batch[i]["text"],
                        "language": batch[i]["language"],
                        "start_ms": current_time_ms,
                        "end_ms": end_time_ms,
                    })
                    current_time_ms = end_time_ms + pause_ms
                else:
                    logger.warning(f"Empty audio chunk for segment {i}")

        return audio_chunks, errors, timed_segments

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
        speed: str = "1.0",
        emotion: str = "neutral",
    ) -> Tuple[Path, str, List[Dict[str, Any]]]:
        """
        Выполнить синтез. Возвращает (путь_к_файлу, имя_файла, сегменты_с_таймингами).
        Raises: ValidationError, YandexAuthError, YandexAPIError, SynthesisError.

        Args:
            text: Text to synthesize
            voice: Primary voice name
            voice_ru: Russian voice (for mixed mode)
            voice_en: English voice (for mixed mode)
            format: Audio format
            sample_rate: Sample rate
            language: Language mode ('ru-RU', 'en-US', 'mixed')
            speed: Speech speed (0.1 to 3.0, default 1.0)
            emotion: Voice emotion ('neutral', 'good', 'evil')

        Returns:
            Tuple of (file_path, file_name, segments_with_timing)
            segments_with_timing: [{text, language, start_ms, end_ms}, ...]
        """
        # Validate and sanitize input
        sanitized_text = self._validate(
            text, voice, voice_ru, voice_en, format, sample_rate, language, speed, emotion
        )
        logger.info(
            f"Starting synthesis: {len(sanitized_text)} chars, language={language}, format={format}, speed={speed}, emotion={emotion}"
        )

        if language in ("ru-RU", "en-US"):
            normalized_voice = self.voice_manager.get_voice_for_language(voice, language)
            if normalized_voice != voice:
                logger.warning(
                    f"Voice '{voice}' is not valid for {language}; using '{normalized_voice}'"
                )
            voice = normalized_voice

        if language == "mixed":
            voice_ru = self.voice_manager.get_voice_for_language(voice_ru, "ru-RU")
            voice_en = self.voice_manager.get_voice_for_language(voice_en, "en-US")
            logger.debug(f"Mixed mode: voice_ru={voice_ru}, voice_en={voice_en}")

        iam_token = "" if settings.yandex_api_key else await self.yandex_client.get_iam_token()
        folder_id = self._folder_id or ""

        segments = self._prepare_segments(sanitized_text, language, voice_ru, voice_en)
        logger.debug(f"Prepared {len(segments)} segments for synthesis")

        audio_chunks, errors, timed_segments = await self._synthesize_segments(
            segments,
            voice,
            voice_ru,
            voice_en,
            format,
            sample_rate,
            language,
            iam_token,
            folder_id,
            speed,
            emotion,
        )

        if not audio_chunks:
            logger.error(f"No audio chunks generated. Errors: {errors}")
            self._map_errors_to_exception(errors)

        if len(audio_chunks) != len(segments):
            logger.warning(f"Only {len(audio_chunks)}/{len(segments)} segments synthesized")

        if len(audio_chunks) == 1:
            final_audio = audio_chunks[0]
            logger.debug(f"Single chunk synthesis: {len(final_audio)} bytes")
        else:
            try:
                final_audio = await self.audio_processor.combine_chunks(
                    audio_chunks, format, len(segments)
                )
                logger.debug(f"Combined {len(audio_chunks)} chunks → {len(final_audio)} bytes")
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
        logger.info(f"✅ Synthesis complete: {filename} ({len(final_audio):,} bytes)")
        logger.info(f"Saved {filename} ({len(final_audio) / 1024 / 1024:.1f} MB, {len(timed_segments)} segments)")
        return path, filename, timed_segments

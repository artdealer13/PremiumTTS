"""
Конвейер синтеза — чистая бизнес-логика.
Валидация → сегменты → синтез → склейка → сохранение.
Без HTTP, без FastAPI. Типизированные исключения.
"""

import asyncio
import inspect
import time
import uuid
from pathlib import Path
from typing import List, Dict, Any, Tuple, Callable, Optional

from loguru import logger

from .constants import (
    SYNTHESIS_BATCH_SIZE,
    build_tts_degradation_message,
)
from .language_detector import LanguageDetector
from .voice_manager import VoiceManager
from .text_processor import split_text
from .text_sanitizer import TextSanitizer
from .services.audio_cache import (
    build_content_hash,
    get_cached_audio_if_exists,
    load_cached_timed_segments,
    rebuild_mixed_timed_segments,
    resolve_cached_audio_path,
    save_cached_timed_segments,
    timings_path_for_audio,
)
from .services.audio_merger import merge_audio_chunks
from .services.synthesis_engine import (
    handle_partial_synthesis_errors as engine_handle_partial_synthesis_errors,
    map_errors_to_exception as engine_map_errors_to_exception,
    resolve_provider_context as engine_resolve_provider_context,
    synthesize_segments as engine_synthesize_segments,
)
from .services.text_splitter import prepare_segments
from .services.text_validator import ValidationResult, validate_and_sanitize_input
from .settings import settings

_MIXED_SEGMENTATION_CACHE_VERSION = "lingua-v3"
_DEFAULT_PROVIDER_CONCURRENCY = 4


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
        self._min_mixed_en_segment_chars = max(1, settings.mixed_min_en_segment_chars)
        max_provider_concurrency = int(
            getattr(settings, "tts_provider_max_concurrency", _DEFAULT_PROVIDER_CONCURRENCY)
        )
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            asyncio.set_event_loop(asyncio.new_event_loop())
        self._provider_semaphore = asyncio.Semaphore(max(1, max_provider_concurrency))
        self._inflight_lock = asyncio.Lock()
        self._inflight_requests: Dict[str, asyncio.Future] = {}

    @classmethod
    def build_degradation_message(cls, degradation_reason: str) -> str:
        return build_tts_degradation_message(degradation_reason)

    @staticmethod
    def _normalize_for_hash(value: str) -> str:
        # Backward-compatible thin wrapper for tests and internal callers.
        from .services.audio_cache import normalize_for_hash

        return normalize_for_hash(value)

    def _build_content_hash(
        self,
        text: str,
        language: str,
        format: str,
        sample_rate: str,
        speed: str,
        pitch_shift: int,
        emotion: str,
        style: str,
        use_ssml: bool,
        voice: str,
        voice_ru: str,
        voice_en: str,
    ) -> str:
        return build_content_hash(
            text=text,
            language=language,
            format=format,
            sample_rate=sample_rate,
            speed=speed,
            pitch_shift=pitch_shift,
            emotion=emotion,
            style=style,
            use_ssml=use_ssml,
            voice=voice,
            voice_ru=voice_ru,
            voice_en=voice_en,
            mixed_segmentation_cache_version=_MIXED_SEGMENTATION_CACHE_VERSION,
        )

    @staticmethod
    def _timings_path_for_audio(audio_path: Path) -> Path:
        return timings_path_for_audio(audio_path)

    @staticmethod
    def _write_audio_atomically(path: Path, final_audio: bytes) -> None:
        """Write audio bytes atomically via .tmp file, cleaning leftovers on failure."""
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        try:
            tmp_path.write_bytes(final_audio)
            tmp_path.replace(path)  # atomic on the same filesystem
        except OSError:
            tmp_path.unlink(missing_ok=True)
            raise

    @staticmethod
    def _compute_word_alignment(
        timed_segments: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Proportional interpolation: split each segment's time window across its
        words, weighted by character count so longer words get more time.

        Returns flat list: [{word, start_ms, end_ms, lang}]
        """
        result: List[Dict[str, Any]] = []
        for seg in timed_segments:
            words = seg["text"].split()
            if not words:
                continue
            duration = max(seg["end_ms"] - seg["start_ms"], 1)
            lang = seg["language"]
            char_counts = [max(len(w), 1) for w in words]
            total_chars = sum(char_counts)
            t = seg["start_ms"]
            for word, chars in zip(words, char_counts):
                word_ms = round(duration * chars / total_chars)
                result.append({"word": word, "start_ms": t, "end_ms": t + word_ms, "lang": lang})
                t += word_ms
        return result

    def _load_cached_timed_segments(self, audio_path: Path) -> List[Dict[str, Any]]:
        return load_cached_timed_segments(audio_path)

    def _save_cached_timed_segments(
        self, audio_path: Path, timed_segments: List[Dict[str, Any]]
    ) -> None:
        save_cached_timed_segments(audio_path, timed_segments)

    @staticmethod
    def _rebuild_mixed_timed_segments(
        segments: List[Dict[str, Any]],
        word_duration_ms: int = 120,
        pause_ms: int = 50,
    ) -> List[Dict[str, Any]]:
        return rebuild_mixed_timed_segments(
            segments,
            word_duration_ms=word_duration_ms,
            pause_ms=pause_ms,
        )

    def _resolve_cached_audio_path(self, cache_hash: str, format: str) -> Tuple[Path, str]:
        return resolve_cached_audio_path(self.audio_dir, cache_hash, format)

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
        pitch_shift: int,
        emotion: str,
        style: str,
        use_ssml: bool,
    ) -> str:
        """Валидация и санитизация входных данных. Returns sanitized text."""
        validated: ValidationResult = validate_and_sanitize_input(
            text=text,
            voice=voice,
            voice_ru=voice_ru,
            voice_en=voice_en,
            format=format,
            sample_rate=sample_rate,
            language=language,
            speed=speed,
            pitch_shift=pitch_shift,
            emotion=emotion,
            style=style,
            use_ssml=use_ssml,
            text_sanitizer=self.text_sanitizer,
        )
        logger.debug(f"Text sanitized: {len(text)} -> {len(validated.sanitized_text)} chars")
        if validated.contains_ssml:
            logger.debug("SSML markers detected in input text")
        return validated.sanitized_text

    def _prepare_segments(
        self,
        text: str,
        language: str,
        voice_ru: str,
        voice_en: str,
    ) -> List[Dict[str, Any]]:
        """Подготовка сегментов. Mixed: детекция. Иначе: разбивка по длине."""
        return prepare_segments(
            text=text,
            language=language,
            language_detector=self.language_detector,
            split_text_func=split_text,
            mixed_segment_limit=settings.mixed_segment_limit,
            min_mixed_en_segment_chars=self._min_mixed_en_segment_chars,
        )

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
        style: str,
        use_ssml: bool,
        volume: float,
        pitch_shift: int,
        tts_client,
        request_id: str,
        session_id: str = "",
        allow_quality_degradation: bool = True,
        progress_callback: Optional[Callable[[Dict[str, Any]], Any]] = None,
        synthesis_started_at: float = 0.0,
    ) -> Tuple[List[bytes], List[str], List[Dict[str, Any]]]:
        """Синтез сегментов батчами. Returns (audio_chunks, errors, timed_segments)."""
        return await engine_synthesize_segments(
            segments=segments,
            voice=voice,
            voice_ru=voice_ru,
            voice_en=voice_en,
            format=format,
            sample_rate=sample_rate,
            language=language,
            iam_token=iam_token,
            folder_id=folder_id,
            speed=speed,
            emotion=emotion,
            style=style,
            use_ssml=use_ssml,
            volume=volume,
            pitch_shift=pitch_shift,
            yandex_client=tts_client,
            audio_processor=self.audio_processor,
            provider_semaphore=self._provider_semaphore,
            synthesis_batch_size=SYNTHESIS_BATCH_SIZE,
            request_id=request_id,
            session_id=session_id,
            allow_quality_degradation=allow_quality_degradation,
            progress_callback=progress_callback,
            synthesis_started_at=synthesis_started_at,
        )

    async def _emit_progress_event(
        self,
        progress_callback: Optional[Callable[[Dict[str, Any]], Any]],
        event: Dict[str, Any],
    ) -> None:
        if progress_callback is None:
            return
        maybe_awaitable = progress_callback(event)
        if inspect.isawaitable(maybe_awaitable):
            await maybe_awaitable

    def _map_errors_to_exception(self, errors: List[str]) -> None:
        """Преобразует список ошибок в типизированное исключение."""
        engine_map_errors_to_exception(errors)

    def _handle_partial_synthesis_errors(
        self,
        errors: List[str],
        total_segments: int,
        successful_segments: int,
    ) -> None:
        """Handle partial synthesis failures and raise on unsafe failure ratio."""
        engine_handle_partial_synthesis_errors(
            errors=errors,
            total_segments=total_segments,
            successful_segments=successful_segments,
            map_errors=self._map_errors_to_exception,
        )

    async def _resolve_provider_context(self, tts_client) -> Tuple[str, str]:
        """Resolve IAM token and folder_id for provider calls."""
        return await engine_resolve_provider_context(
            yandex_client=tts_client or self.yandex_client,
            folder_id=self._folder_id,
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
        style: str = "default",
        use_ssml: bool = False,
        volume: float = 0.0,
        pitch_shift: int = 0,
        tts_client=None,
        request_id: str = "",
        session_id: str = "",
        allow_quality_degradation: bool = True,
        progress_callback: Optional[Callable[[Dict[str, Any]], Any]] = None,
    ) -> Tuple[Path, str, List[Dict[str, Any]], List[str]]:
        """
        Выполнить синтез. Возвращает (путь_к_файлу, имя_файла, сегменты_с_таймингами, errors).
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
            pitch_shift: Pitch shift in Hz (-1000 to 1000, default 0)
            emotion: Voice emotion ('neutral', 'good', 'evil')
            style: Speech role/style hint for supported voices
            use_ssml: If True, pass input as SSML markup
            volume: Volume hint for v3 synthesis path

        Returns:
            Tuple of (file_path, file_name, segments_with_timing, errors)
            segments_with_timing: [{text, language, start_ms, end_ms}, ...]
        """
        t_start = time.perf_counter()
        req_id = request_id or uuid.uuid4().hex[:8]
        synth_id = uuid.uuid4().hex[:8]
        logger.info(f"[SYNTH:{synth_id}] START voice={voice} " f"lang={language} chars={len(text)}")

        await self._emit_progress_event(
            progress_callback,
            {
                "event": "progress",
                "request_id": req_id,
                "progress": 0,
                "seconds_elapsed": 0,
                "estimated_remaining": 0,
            },
        )

        # Validate and sanitize input
        sanitized_text = self._validate(
            text,
            voice,
            voice_ru,
            voice_en,
            format,
            sample_rate,
            language,
            speed,
            pitch_shift,
            emotion,
            style,
            use_ssml,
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
            voice_en = self.voice_manager.get_voice_for_language(
                voice_en,
                "en-US",
                strict_unknown=True,
            )
            logger.info(f"Mixed voice selection: voice_ru={voice_ru}, voice_en={voice_en}")

        cache_hash = self._build_content_hash(
            text=sanitized_text,
            language=language,
            format=format,
            sample_rate=sample_rate,
            speed=speed,
            pitch_shift=pitch_shift,
            emotion=emotion,
            style=style,
            use_ssml=use_ssml,
            voice=voice,
            voice_ru=voice_ru,
            voice_en=voice_en,
        )
        cached_path, cached_filename = self._resolve_cached_audio_path(cache_hash, format)
        cached_result = get_cached_audio_if_exists(
            cached_path=cached_path,
            cached_filename=cached_filename,
            language=language,
            sanitized_text=sanitized_text,
            voice_ru=voice_ru,
            voice_en=voice_en,
            prepare_segments_func=self._prepare_segments,
        )
        if cached_result:
            path_cached, filename_cached, timed_segments_cached = cached_result
            try:
                size_kb_cached = path_cached.stat().st_size / 1024 if path_cached.exists() else 0
            except OSError:
                size_kb_cached = 0
            logger.info(f"[SYNTH:{synth_id}] DONE ok bytes={int(size_kb_cached * 1024)}")
            await self._emit_progress_event(
                progress_callback,
                {
                    "event": "finished",
                    "request_id": req_id,
                    "progress": 100,
                    "seconds_elapsed": max(0, int(time.perf_counter() - t_start)),
                    "estimated_remaining": 0,
                    "chunk_done": len(timed_segments_cached),
                    "total_chunks": len(timed_segments_cached),
                },
            )
            return path_cached, filename_cached, timed_segments_cached, []

        # Deduplicate concurrent identical synthesis requests.
        current_loop = asyncio.get_running_loop()
        async with self._inflight_lock:
            inflight_future = self._inflight_requests.get(cache_hash)
            if inflight_future is None:
                inflight_future = current_loop.create_future()
                inflight_future.add_done_callback(
                    lambda fut: fut.exception() if fut.done() and not fut.cancelled() else None
                )
                self._inflight_requests[cache_hash] = inflight_future
                is_owner = True
            else:
                is_owner = False

        if not is_owner:
            logger.info(f"In-flight dedup hit: CACHE_{cache_hash[:16]}")
            result = await inflight_future
            return result

        try:
            active_tts_client = tts_client or self.yandex_client
            iam_token, folder_id = await self._resolve_provider_context(active_tts_client)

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
                style,
                use_ssml,
                volume,
                pitch_shift,
                active_tts_client,
                request_id=req_id,
                session_id=session_id,
                allow_quality_degradation=allow_quality_degradation,
                progress_callback=progress_callback,
                synthesis_started_at=t_start,
            )

            if not audio_chunks:
                logger.error(f"No audio chunks generated. Errors: {errors}")
                self._map_errors_to_exception(errors)

            self._handle_partial_synthesis_errors(
                errors=errors,
                total_segments=len(segments),
                successful_segments=len(audio_chunks),
            )

            final_audio = await merge_audio_chunks(
                audio_chunks=audio_chunks,
                audio_processor=self.audio_processor,
                format=format,
                segment_count=len(segments),
            )

            path, filename = self._resolve_cached_audio_path(cache_hash, format)

            # Atomic write: write to .tmp then rename so partial writes never pollute cache.
            self._write_audio_atomically(path, final_audio)
            self._save_cached_timed_segments(path, timed_segments)

            failed_chunks = errors
            total_chunks = len(segments)
            audio_bytes = final_audio
            if failed_chunks:
                logger.warning(
                    f"[SYNTH:{synth_id}] DONE partial=true "
                    f"failed={len(failed_chunks)}/{total_chunks}"
                )
            else:
                logger.info(f"[SYNTH:{synth_id}] DONE ok bytes={len(audio_bytes)}")

            await self._emit_progress_event(
                progress_callback,
                {
                    "event": "finished",
                    "request_id": req_id,
                    "progress": 100,
                    "seconds_elapsed": max(0, int(time.perf_counter() - t_start)),
                    "estimated_remaining": 0,
                    "chunk_done": len(audio_chunks),
                    "total_chunks": len(segments),
                },
            )

            result = (path, filename, timed_segments, errors)
            inflight_future.set_result(result)
            return result
        except Exception as exc:
            elapsed_fail = time.perf_counter() - t_start
            logger.error(
                f"[SYNTH:{synth_id}] FAIL | {elapsed_fail:.2f}s | "
                f"{type(exc).__name__}: {str(exc)[:200]}"
            )
            await self._emit_progress_event(
                progress_callback,
                {
                    "event": "failed",
                    "request_id": req_id,
                    "progress": 100,
                    "seconds_elapsed": max(0, int(elapsed_fail)),
                    "estimated_remaining": 0,
                    "error": str(exc)[:300],
                },
            )
            inflight_future.set_exception(exc)
            raise
        finally:
            async with self._inflight_lock:
                self._inflight_requests.pop(cache_hash, None)

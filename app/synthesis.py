"""
Конвейер синтеза — чистая бизнес-логика.
Валидация → сегменты → синтез → склейка → сохранение.
Без HTTP, без FastAPI. Типизированные исключения.
"""

import asyncio
import hashlib
import json
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple

from loguru import logger
from pydub.exceptions import CouldntDecodeError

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

# EN segments in mixed mode are synthesized slightly slower for clarity.
_ADAPTIVE_SPEED_EN_FACTOR = 0.85
_MIXED_SEGMENTATION_CACHE_VERSION = "lingua-v3"
_DEFAULT_PROVIDER_CONCURRENCY = 4
_VALID_STYLES = {
    "default",
    "neutral",
    "good",
    "evil",
    "friendly",
    "strict",
    "whisper",
    "modern",
    "classic",
}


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
        self._provider_semaphore = asyncio.Semaphore(max(1, max_provider_concurrency))
        self._inflight_lock = asyncio.Lock()
        self._inflight_requests: Dict[str, asyncio.Future] = {}

    @staticmethod
    def _merge_adjacent_segments(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Merge adjacent segments with the same language."""
        if not segments:
            return []

        merged: List[Dict[str, Any]] = [dict(segments[0])]
        for seg in segments[1:]:
            seg_text = (seg.get("text") or "").strip()
            if not seg_text:
                continue

            if merged[-1]["language"] == seg["language"]:
                merged[-1]["text"] = f"{merged[-1]['text']} {seg_text}".strip()
            else:
                merged.append({"text": seg_text, "language": seg["language"]})
        return merged

    def _is_special_short_english_term(self, segment_text: str) -> bool:
        """Return True for short EN terms that should keep EN voice switch."""
        normalized = re.sub(r"[^A-Za-z]", "", (segment_text or "")).lower()
        if not normalized:
            return False

        if normalized in {"hi", "hello"}:
            return True

        if normalized in self.language_detector.LOANWORDS:
            return True

        # Strip whitespace AND internal dots so "V.I.P." → "VIP", "U.S.A." → "USA"
        compact = re.sub(r"[\s.]", "", segment_text or "")
        if re.fullmatch(r"[A-Z]{2,6}", compact):
            return True

        return False

    def _smooth_mixed_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Avoid choppy speech by collapsing very short EN inserts into RU context."""
        if not segments:
            return []

        adjusted: List[Dict[str, Any]] = []
        collapsed_count = 0

        for seg in segments:
            seg_text = (seg.get("text") or "").strip()
            seg_lang = seg.get("language")
            if not seg_text:
                continue

            if seg_lang == "en-US":
                letters_only = re.sub(r"[^A-Za-z]", "", seg_text)
                if len(
                    letters_only
                ) < self._min_mixed_en_segment_chars and not self._is_special_short_english_term(
                    seg_text
                ):
                    seg_lang = "ru-RU"
                    collapsed_count += 1

            adjusted.append({"text": seg_text, "language": seg_lang})

        merged = self._merge_adjacent_segments(adjusted)
        if collapsed_count:
            logger.info(f"Mixed smoothing: collapsed {collapsed_count} short EN segment(s) into RU")
        return merged

    @staticmethod
    def _normalize_for_hash(value: str) -> str:
        return (value or "").strip()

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
        payload = {
            "text": self._normalize_for_hash(text),
            "language": self._normalize_for_hash(language),
            "format": self._normalize_for_hash(format),
            "sample_rate": self._normalize_for_hash(sample_rate),
            "speed": self._normalize_for_hash(speed),
            "pitch_shift": int(pitch_shift),
            "emotion": self._normalize_for_hash(emotion),
            "style": self._normalize_for_hash(style),
            "use_ssml": bool(use_ssml),
            "voice": self._normalize_for_hash(voice),
            "voice_ru": self._normalize_for_hash(voice_ru),
            "voice_en": self._normalize_for_hash(voice_en),
            # Mixed mode uses per-segment adaptive speeds — include in hash so
            # caches built before adaptive pacing are not reused.
            "adaptive_pacing": language == "mixed",
            # Mixed detector evolves frequently; bumping version invalidates stale
            # cached audio/segments generated with older boundary rules.
            "mixed_segmentation_version": (
                _MIXED_SEGMENTATION_CACHE_VERSION if language == "mixed" else ""
            ),
        }
        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @staticmethod
    def _timings_path_for_audio(audio_path: Path) -> Path:
        return audio_path.with_suffix(audio_path.suffix + ".segments.json")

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
        timings_path = self._timings_path_for_audio(audio_path)
        if not timings_path.exists():
            return []

        try:
            data = json.loads(timings_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except (OSError, json.JSONDecodeError) as err:
            logger.warning(f"Failed to read timing cache {timings_path.name}: {err}")
        return []

    def _save_cached_timed_segments(
        self, audio_path: Path, timed_segments: List[Dict[str, Any]]
    ) -> None:
        timings_path = self._timings_path_for_audio(audio_path)
        try:
            timings_path.write_text(
                json.dumps(timed_segments, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )
        except OSError as err:
            logger.warning(f"Failed to write timing cache {timings_path.name}: {err}")

    @staticmethod
    def _rebuild_mixed_timed_segments(
        segments: List[Dict[str, Any]],
        word_duration_ms: int = 120,
        pause_ms: int = 50,
    ) -> List[Dict[str, Any]]:
        """Reconstruct approximate timing map for mixed cached audio when metadata is missing."""
        cursor = 0
        rebuilt_timed_segments: List[Dict[str, Any]] = []

        for segment in segments:
            duration = max(1, len((segment.get("text") or "").split())) * word_duration_ms
            rebuilt_timed_segments.append(
                {
                    "text": segment.get("text", ""),
                    "language": segment.get("language", "ru-RU"),
                    "start_ms": cursor,
                    "end_ms": cursor + duration,
                }
            )
            cursor += duration + pause_ms

        return rebuilt_timed_segments

    def _resolve_cached_audio_path(self, cache_hash: str, format: str) -> Tuple[Path, str]:
        ext = {"mp3": "mp3", "oggopus": "ogg", "lpcm": "wav"}.get(format, "mp3")
        filename = f"CACHE_{cache_hash[:16]}.{ext}"
        return self.audio_dir / filename, filename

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
        if language not in ("ru-RU", "en-US", "mixed"):
            raise ValidationError("Неподдерживаемый язык. Используйте ru-RU, en-US или mixed.")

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

        try:
            pitch_value = int(pitch_shift)
        except (TypeError, ValueError):
            raise ValidationError("Неподдерживаемый pitch_shift. Допустимо: от -1000 до 1000")

        if not -1000 <= pitch_value <= 1000:
            raise ValidationError("Неподдерживаемый pitch_shift. Допустимо: от -1000 до 1000")

        allowed_emotions = {"neutral", "good", "evil"}
        if not emotion or str(emotion).strip().lower() not in allowed_emotions:
            raise ValidationError("Неподдерживаемая эмоция. Используйте: neutral, good или evil")

        if not style:
            style = "default"
        style_normalized = str(style).strip().lower()
        if style_normalized not in _VALID_STYLES:
            raise ValidationError(
                "Неподдерживаемый стиль (role). Используйте: default, neutral, good, evil, "
                "friendly, strict, whisper, modern или classic"
            )

        if not isinstance(use_ssml, bool):
            raise ValidationError("Параметр SSML должен быть булевым значением")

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
            segments = self._smooth_mixed_segments(segments)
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
        style: str,
        use_ssml: bool,
        pitch_shift: int,
    ) -> Tuple[List[bytes], List[str], List[Dict[str, Any]]]:
        """Синтез сегментов батчами. Returns (audio_chunks, errors, timed_segments)."""
        batch_size = SYNTHESIS_BATCH_SIZE if len(segments) > 10 else len(segments)
        audio_chunks: List[bytes] = []
        errors: List[str] = []
        timed_segments: List[Dict[str, Any]] = []
        current_time_ms = 0
        pause_ms = 100 if len(segments) > 10 else 50

        async def _call_provider(
            text: str,
            seg_voice: str,
            seg_language: str,
            seg_speed: str,
        ):
            async with self._provider_semaphore:
                return await self.yandex_client.synthesize_with_retry(
                    text,
                    seg_voice,
                    seg_language,
                    format if format != "oggopus" else "oggopus",
                    sample_rate,
                    folder_id,
                    iam_token,
                    seg_speed,
                    emotion,
                    style,
                    use_ssml,
                    pitch_shift,
                )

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
                # Adaptive pacing: EN segments in mixed mode synthesized at 0.85×
                # the user-chosen speed so academic terms are clearer.
                if language == "mixed" and seg["language"] == "en-US":
                    seg_speed = str(round(float(speed) * _ADAPTIVE_SPEED_EN_FACTOR, 2))
                else:
                    seg_speed = speed
                tasks.append(_call_provider(seg["text"], seg_voice, seg["language"], seg_speed))
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for i, res in enumerate(results):
                if isinstance(res, Exception):
                    # Typed app errors may have empty Exception args; keep user_message for mapping.
                    msg = getattr(res, "user_message", "") or str(res) or res.__class__.__name__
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
                    timed_segments.append(
                        {
                            "text": batch[i]["text"],
                            "language": batch[i]["language"],
                            "start_ms": current_time_ms,
                            "end_ms": end_time_ms,
                        }
                    )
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

    def _handle_partial_synthesis_errors(
        self,
        errors: List[str],
        total_segments: int,
        successful_segments: int,
    ) -> None:
        """Handle partial synthesis failures and raise on unsafe failure ratio."""
        if not errors:
            return

        error_ratio = len(errors) / total_segments
        if error_ratio > 0.5:
            # Majority of segments failed — returning a fragment is worse than an error
            logger.error(
                f"Partial failure threshold exceeded: "
                f"{len(errors)}/{total_segments} segments failed ({error_ratio:.0%})"
            )
            self._map_errors_to_exception(errors)
        else:
            logger.warning(
                f"Partial synthesis: {successful_segments}/{total_segments} segments OK "
                f"({error_ratio:.0%} failure rate) — returning partial audio"
            )

    async def _resolve_provider_context(self) -> Tuple[str, str]:
        """Resolve IAM token and folder_id for provider calls."""
        iam_token = "" if settings.yandex_api_key else await self.yandex_client.get_iam_token()
        folder_id = self._folder_id or ""
        return iam_token, folder_id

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
        pitch_shift: int = 0,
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
            pitch_shift: Pitch shift in Hz (-1000 to 1000, default 0)
            emotion: Voice emotion ('neutral', 'good', 'evil')
            style: Speech role/style hint for supported voices
            use_ssml: If True, pass input as SSML markup

        Returns:
            Tuple of (file_path, file_name, segments_with_timing)
            segments_with_timing: [{text, language, start_ms, end_ms}, ...]
        """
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
        logger.info(
            f"Starting synthesis: {len(sanitized_text)} chars, language={language}, format={format}, speed={speed}, pitch_shift={pitch_shift}, emotion={emotion}, style={style}, use_ssml={use_ssml}"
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
        if cached_path.exists() and cached_path.stat().st_size > 0:
            logger.info(f"✅ Cache hit: {cached_filename} (skip Yandex synthesis)")
            cached_segments = self._load_cached_timed_segments(cached_path)
            if not cached_segments and language == "mixed":
                logger.warning(
                    "Cache hit without timing metadata for mixed mode; rebuilding segments from detector"
                )
                rebuilt = self._prepare_segments(sanitized_text, language, voice_ru, voice_en)
                cached_segments = self._rebuild_mixed_timed_segments(rebuilt)
                self._save_cached_timed_segments(cached_path, cached_segments)

            return cached_path, cached_filename, cached_segments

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
            iam_token, folder_id = await self._resolve_provider_context()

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
                pitch_shift,
            )

            if not audio_chunks:
                logger.error(f"No audio chunks generated. Errors: {errors}")
                self._map_errors_to_exception(errors)

            self._handle_partial_synthesis_errors(
                errors=errors,
                total_segments=len(segments),
                successful_segments=len(audio_chunks),
            )

            if len(audio_chunks) == 1:
                final_audio = audio_chunks[0]
                logger.debug(f"Single chunk synthesis: {len(final_audio)} bytes")
            else:
                try:
                    final_audio = await self.audio_processor.combine_chunks(
                        audio_chunks, format, len(segments)
                    )
                    logger.debug(f"Combined {len(audio_chunks)} chunks → {len(final_audio)} bytes")
                except (CouldntDecodeError, OSError, ValueError, RuntimeError) as e:
                    logger.error(f"Audio combination failed: {e}")
                    raise SynthesisError(f"Failed to combine audio chunks: {e}") from e

            path, filename = self._resolve_cached_audio_path(cache_hash, format)

            # Atomic write: write to .tmp then rename so partial writes never pollute cache.
            self._write_audio_atomically(path, final_audio)
            self._save_cached_timed_segments(path, timed_segments)
            logger.info(f"✅ Synthesis complete: {filename} ({len(final_audio):,} bytes)")
            logger.info(
                f"Saved {filename} ({len(final_audio) / 1024 / 1024:.1f} MB, {len(timed_segments)} segments)"
            )
            result = (path, filename, timed_segments)
            inflight_future.set_result(result)
            return result
        except Exception as exc:
            inflight_future.set_exception(exc)
            raise
        finally:
            async with self._inflight_lock:
                self._inflight_requests.pop(cache_hash, None)

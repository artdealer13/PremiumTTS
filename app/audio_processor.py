"""Audio processing and combination"""

import io
import asyncio
import tempfile
import os
import threading
import wave
from typing import List
from pydub import AudioSegment
from pydub.effects import normalize
from pydub.silence import detect_nonsilent
from pydub.exceptions import CouldntDecodeError

try:
    from mutagen import File as MutagenFile
except Exception:  # pragma: no cover - optional dependency fallback
    MutagenFile = None

from loguru import logger

from .constants import AUDIO_PAUSE_LONG_MS, AUDIO_PAUSE_SHORT_MS, AUDIO_PAUSE_THRESHOLD
from .exceptions import AudioProcessingError


class AudioProcessor:
    """Processes and combines audio chunks"""

    def __init__(self):
        self._duration_sem = None
        self._init_lock = threading.Lock()  # Protects lazy semaphore creation

    def process_chunk(self, audio_content: bytes, chunk_index: int, format: str) -> AudioSegment:
        """Process single audio chunk. Raises AudioProcessingError if FFmpeg fails."""
        try:
            audio_io = io.BytesIO(audio_content)
            if format == "oggopus":
                return AudioSegment.from_ogg(audio_io)
            elif format == "lpcm":
                return AudioSegment.from_wav(audio_io)
            else:
                return AudioSegment.from_mp3(audio_io)
        except CouldntDecodeError as e:
            # FFmpeg decoder error - not recoverable, must fail
            logger.error(f"FFmpeg decode error on chunk {chunk_index}: {e}")
            raise AudioProcessingError(f"Failed to decode audio chunk {chunk_index}: FFmpeg error")
        except (OSError, ValueError) as e:
            # Try fallback with temporary file (file I/O issue)
            logger.debug(f"In-memory decode failed for chunk {chunk_index}, trying temp file: {e}")
            try:
                return self._process_via_temp_file(audio_content, format)
            except Exception as temp_error:
                logger.error(f"FFmpeg failed on temp file (chunk {chunk_index}): {temp_error}")
                raise AudioProcessingError(
                    f"Failed to process audio chunk {chunk_index}: {temp_error}"
                )

    def _process_via_temp_file(self, audio_content: bytes, format: str) -> AudioSegment:
        """Process audio using temporary file"""
        file_ext = "ogg" if format == "oggopus" else "wav" if format == "lpcm" else "mp3"
        with tempfile.NamedTemporaryFile(
            prefix="premiumtts_", suffix=f".{file_ext}", delete=False
        ) as temp_file:
            temp_file.write(audio_content)
            temp_path = temp_file.name

        try:
            if format == "oggopus":
                return AudioSegment.from_ogg(temp_path)
            elif format == "lpcm":
                return AudioSegment.from_wav(temp_path)
            else:
                return AudioSegment.from_mp3(temp_path)
        finally:
            try:
                os.unlink(temp_path)
            except OSError:
                pass

    def get_chunk_duration_ms(self, audio_content: bytes, format: str) -> int:
        """Get duration of audio chunk in milliseconds."""
        try:
            segment = self.process_chunk(audio_content, 0, format)
            return len(segment)  # pydub AudioSegment length is in ms
        except (AudioProcessingError, CouldntDecodeError, OSError, ValueError, RuntimeError) as e:
            error_summary = self._summarize_duration_error(e)
            logger.warning(f"Audio duration via FFmpeg failed: {error_summary}")

            mutagen_duration = self._duration_via_mutagen(audio_content, format)
            if mutagen_duration is not None:
                logger.info(f"Audio duration resolved via mutagen fallback: {mutagen_duration}ms")
                return mutagen_duration

            pydub_temp_duration = self._duration_via_pydub_temp(audio_content, format)
            if pydub_temp_duration is not None:
                logger.info(
                    f"Audio duration resolved via pydub temp-file fallback: {pydub_temp_duration}ms"
                )
                return pydub_temp_duration

            wav_duration = self._duration_via_wave(audio_content, format)
            if wav_duration is not None:
                logger.info(f"Audio duration resolved via wave fallback: {wav_duration}ms")
                return wav_duration

            logger.warning("Audio duration detection failed after all fallbacks")
            return 0

    @staticmethod
    def _summarize_duration_error(error: Exception) -> str:
        error_lines = [
            line.strip()
            for line in str(error).split("\n")
            if line.strip() and not line.startswith("  ") and "ffmpeg version" not in line.lower()
        ]
        if error_lines:
            return error_lines[0][:200]
        return str(error)[:200]

    @staticmethod
    def _format_extension(format_name: str) -> str:
        if format_name == "oggopus":
            return "ogg"
        if format_name == "lpcm":
            return "wav"
        return "mp3"

    def _duration_via_mutagen(self, audio_content: bytes, format: str):
        if MutagenFile is None:
            return None

        audio_io = io.BytesIO(audio_content)
        audio_io.name = f"chunk.{self._format_extension(format)}"

        try:
            parsed = MutagenFile(audio_io)
            length_seconds = getattr(getattr(parsed, "info", None), "length", None)
            if length_seconds is None:
                return None
            return max(0, int(round(float(length_seconds) * 1000)))
        except Exception as exc:
            logger.debug(f"Mutagen duration fallback failed: {exc}")
            return None

    def _duration_via_pydub_temp(self, audio_content: bytes, format: str):
        try:
            segment = self._process_via_temp_file(audio_content, format)
            return len(segment)
        except Exception as exc:
            logger.debug(f"Pydub temp-file duration fallback failed: {exc}")
            return None

    @staticmethod
    def _duration_via_wave(audio_content: bytes, format: str):
        if format != "lpcm":
            return None
        try:
            with wave.open(io.BytesIO(audio_content), "rb") as wav_file:
                frame_rate = wav_file.getframerate()
                frame_count = wav_file.getnframes()
                if frame_rate <= 0:
                    return None
                return int(round((frame_count / float(frame_rate)) * 1000))
        except Exception as exc:
            logger.debug(f"Wave duration fallback failed: {exc}")
            return None

    async def get_chunk_duration_ms_async(self, audio_content: bytes, format: str) -> int:
        """Non-blocking duration probe offloaded to thread pool."""
        loop = asyncio.get_running_loop()
        # Thread-safe lazy initialization of semaphore
        if self._duration_sem is None:
            with self._init_lock:
                if self._duration_sem is None:
                    self._duration_sem = asyncio.Semaphore(4)
        async with self._duration_sem:
            return await loop.run_in_executor(
                None, self.get_chunk_duration_ms, audio_content, format
            )

    async def combine_chunks(
        self, audio_chunks: List[bytes], format: str, total_segments: int
    ) -> bytes:
        """Combine multiple audio chunks into one. Raises AudioProcessingError on FFmpeg failure."""
        logger.info(f"Combining {len(audio_chunks)} audio chunks...")

        if not audio_chunks:
            raise AudioProcessingError("No audio chunks to combine")

        loop = asyncio.get_running_loop()

        # Process all chunks in parallel
        tasks = [
            loop.run_in_executor(None, self.process_chunk, chunk, i + 1, format)
            for i, chunk in enumerate(audio_chunks)
        ]

        # Let exceptions propagate - don't use return_exceptions=True
        # If any chunk fails to decode, the whole operation fails
        audio_segments = await asyncio.gather(*tasks)

        if not audio_segments:
            raise AudioProcessingError("Failed to process any audio chunks")

        # Combine in thread pool
        pause_duration = (
            AUDIO_PAUSE_LONG_MS if total_segments > AUDIO_PAUSE_THRESHOLD else AUDIO_PAUSE_SHORT_MS
        )
        final_content = await loop.run_in_executor(
            None, self._combine_sync, audio_segments, format, pause_duration
        )

        logger.info(
            f"Combined {len(audio_segments)} chunks ({len(final_content) / 1024 / 1024:.1f} MB)"
        )
        return final_content

    def _combine_sync(
        self, segments: List[AudioSegment], format: str, pause_duration: int
    ) -> bytes:
        """Synchronous audio combination"""
        combined = AudioSegment.empty()
        pause = AudioSegment.silent(duration=pause_duration)

        for i, segment in enumerate(segments):
            if i > 0:
                combined += pause
            combined += segment

        # === POST-PROCESSING ===
        combined = self._trim_edges(combined)
        combined = self._normalize_target_dbfs(combined, target_dbfs=-16.0)

        # Export
        buffer = io.BytesIO()
        if format == "oggopus":
            combined.export(
                buffer, format="ogg", codec="libopus", parameters=["-ar", "48000", "-ac", "1"]
            )
        elif format == "lpcm":
            combined.export(
                buffer, format="wav", parameters=["-ar", "48000", "-ac", "1", "-sample_fmt", "s16"]
            )
        else:
            combined.export(
                buffer, format="mp3", bitrate="128k", parameters=["-ar", "48000", "-ac", "1"]
            )

        return buffer.getvalue()

    @staticmethod
    def _trim_edges(
        segment: AudioSegment,
        silence_thresh_db: int = -45,
        min_silence_ms: int = 90,
        keep_ms: int = 60,
    ) -> AudioSegment:
        """Убирает тишину по краям аудио."""
        ranges = detect_nonsilent(
            segment,
            min_silence_len=min_silence_ms,
            silence_thresh=silence_thresh_db,
        )
        if not ranges:
            return segment
        start = max(0, ranges[0][0] - keep_ms)
        end = min(len(segment), ranges[-1][1] + keep_ms)
        return segment[start:end]

    @staticmethod
    def _normalize_target_dbfs(
        segment: AudioSegment,
        target_dbfs: float = -16.0,
        max_gain_db: float = 8.0,
    ) -> AudioSegment:
        """Нормализует громкость до целевого уровня."""
        if len(segment) == 0:
            return segment
        normalized = normalize(segment)
        delta = target_dbfs - normalized.dBFS
        delta = max(-max_gain_db, min(max_gain_db, delta))
        return normalized.apply_gain(delta)

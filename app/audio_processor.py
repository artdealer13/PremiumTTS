"""Audio processing and combination"""
import io
import asyncio
import tempfile
import os
import threading
from typing import List
from pydub import AudioSegment
from pydub.exceptions import CouldntDecodeError

from loguru import logger

from .constants import AUDIO_PAUSE_LONG_MS, AUDIO_PAUSE_SHORT_MS, AUDIO_PAUSE_THRESHOLD

class AudioProcessor:
    """Processes and combines audio chunks"""

    def __init__(self):
        self._duration_sem = None
        self._init_lock = threading.Lock()  # Protects lazy semaphore creation
    
    def process_chunk(self, audio_content: bytes, chunk_index: int, format: str) -> AudioSegment:
        """Process single audio chunk"""
        try:
            audio_io = io.BytesIO(audio_content)
            if format == "oggopus":
                return AudioSegment.from_ogg(audio_io)
            elif format == "lpcm":
                return AudioSegment.from_wav(audio_io)
            else:
                return AudioSegment.from_mp3(audio_io)
        except (CouldntDecodeError, OSError, ValueError):
            # Fallback: use temp file
            return self._process_via_temp_file(audio_content, format)
    
    def _process_via_temp_file(self, audio_content: bytes, format: str) -> AudioSegment:
        """Process audio using temporary file"""
        file_ext = "ogg" if format == "oggopus" else "wav" if format == "lpcm" else "mp3"
        with tempfile.NamedTemporaryFile(
            prefix="premiumtts_", suffix=f'.{file_ext}', delete=False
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
        except (CouldntDecodeError, OSError, ValueError, RuntimeError) as e:
            logger.warning(f"Could not determine audio duration: {e}")
            return 0

    async def get_chunk_duration_ms_async(self, audio_content: bytes, format: str) -> int:
        """Non-blocking duration probe offloaded to thread pool."""
        loop = asyncio.get_running_loop()
        # Thread-safe lazy initialization of semaphore
        if self._duration_sem is None:
            with self._init_lock:
                if self._duration_sem is None:
                    self._duration_sem = asyncio.Semaphore(4)
        async with self._duration_sem:
            return await loop.run_in_executor(None, self.get_chunk_duration_ms, audio_content, format)

    async def combine_chunks(self, audio_chunks: List[bytes], format: str, 
                            total_segments: int) -> bytes:
        """Combine multiple audio chunks into one"""
        logger.info(f"Combining {len(audio_chunks)} audio chunks...")
        
        loop = asyncio.get_running_loop()
        
        # Process all chunks in parallel
        tasks = [
            loop.run_in_executor(None, self.process_chunk, chunk, i+1, format)
            for i, chunk in enumerate(audio_chunks)
        ]
        
        audio_segments = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter errors
        valid_segments = []
        for segment in audio_segments:
            if isinstance(segment, Exception):
                logger.warning(f"Chunk processing failed: {segment}")
                valid_segments.append(AudioSegment.silent(duration=500))
            else:
                valid_segments.append(segment)
        
        if not valid_segments:
            raise RuntimeError("No audio chunks could be processed")
        
        # Combine in thread pool
        pause_duration = AUDIO_PAUSE_LONG_MS if total_segments > AUDIO_PAUSE_THRESHOLD else AUDIO_PAUSE_SHORT_MS
        final_content = await loop.run_in_executor(
            None, self._combine_sync, valid_segments, format, pause_duration
        )
        
        logger.info(f"Combined {len(valid_segments)} chunks ({len(final_content) / 1024 / 1024:.1f} MB)")
        return final_content
    
    def _combine_sync(self, segments: List[AudioSegment], format: str, pause_duration: int) -> bytes:
        """Synchronous audio combination"""
        combined = AudioSegment.empty()
        pause = AudioSegment.silent(duration=pause_duration)
        
        for i, segment in enumerate(segments):
            if i > 0:
                combined += pause
            combined += segment
        
        # Export
        buffer = io.BytesIO()
        if format == "oggopus":
            combined.export(buffer, format="ogg", codec="libopus", parameters=["-ar", "48000", "-ac", "1"])
        elif format == "lpcm":
            combined.export(buffer, format="wav", parameters=["-ar", "48000", "-ac", "1", "-sample_fmt", "s16"])
        else:
            combined.export(buffer, format="mp3", bitrate="128k", parameters=["-ar", "48000", "-ac", "1"])
        
        return buffer.getvalue()

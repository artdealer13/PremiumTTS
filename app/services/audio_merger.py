"""Audio chunk merge service for synthesis pipeline."""

from __future__ import annotations

import re
from typing import Any, List

from loguru import logger
from pydub.exceptions import CouldntDecodeError

from ..exceptions import SynthesisError


class SynthesisMergeError(SynthesisError):
    """Raised when ffmpeg-based chunk merge fails and output must be rejected."""


_FFMPEG_BAD_FRAME_MARKER = "Failed to find two consecutive MPEG audio frames"


def _extract_ffmpeg_stderr(err: Exception) -> str:
    stderr = getattr(err, "stderr", None)
    if isinstance(stderr, bytes):
        return stderr.decode("utf-8", errors="replace")
    if isinstance(stderr, str):
        return stderr
    return str(err)


def _has_nonzero_returncode(err: Exception, stderr_text: str) -> bool:
    returncode = getattr(err, "returncode", None)
    if isinstance(returncode, int):
        return returncode != 0

    match = re.search(r"(?:return(?:ed)?\s+)?error\s+code:\s*(-?\d+)", stderr_text, re.IGNORECASE)
    if not match:
        return False
    return int(match.group(1)) != 0


async def merge_audio_chunks(
    *,
    audio_chunks: List[bytes],
    audio_processor: Any,
    format: str,
    segment_count: int,
) -> bytes:
    """Merge synthesized audio chunks into a single payload."""
    if len(audio_chunks) == 1:
        final_audio = audio_chunks[0]
        logger.debug(f"Single chunk synthesis: {len(final_audio)} bytes")
        return final_audio

    try:
        final_audio = await audio_processor.combine_chunks(audio_chunks, format, segment_count)
        logger.debug(f"Combined {len(audio_chunks)} chunks -> {len(final_audio)} bytes")
        return final_audio
    except (CouldntDecodeError, OSError, ValueError, RuntimeError) as err:
        stderr_text = _extract_ffmpeg_stderr(err)
        has_bad_frames = _FFMPEG_BAD_FRAME_MARKER in stderr_text
        has_nonzero_returncode = _has_nonzero_returncode(err, stderr_text)

        if has_bad_frames or has_nonzero_returncode:
            logger.error(
                "FFmpeg merge failed with non-normal status; full stderr follows:\n{}",
                stderr_text,
            )
            raise SynthesisMergeError("Failed to combine audio chunks: ffmpeg merge error") from err

        logger.error(f"Audio combination failed: {err}")
        raise SynthesisError(f"Failed to combine audio chunks: {err}") from err

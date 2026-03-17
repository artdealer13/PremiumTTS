"""Audio cache service for synthesis pipeline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from loguru import logger


def normalize_for_hash(value: str) -> str:
    """Normalize payload field before cache-hash generation."""
    return (value or "").strip()


def build_content_hash(
    *,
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
    mixed_segmentation_cache_version: str,
) -> str:
    """Build deterministic cache key for synthesis content and voice settings."""
    payload = {
        "text": normalize_for_hash(text),
        "language": normalize_for_hash(language),
        "format": normalize_for_hash(format),
        "sample_rate": normalize_for_hash(sample_rate),
        "speed": normalize_for_hash(speed),
        "pitch_shift": int(pitch_shift),
        "emotion": normalize_for_hash(emotion),
        "style": normalize_for_hash(style),
        "use_ssml": bool(use_ssml),
        "voice": normalize_for_hash(voice),
        "voice_ru": normalize_for_hash(voice_ru),
        "voice_en": normalize_for_hash(voice_en),
        "adaptive_pacing": language == "mixed",
        "mixed_segmentation_version": (
            mixed_segmentation_cache_version if language == "mixed" else ""
        ),
    }
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def timings_path_for_audio(audio_path: Path) -> Path:
    """Return sidecar JSON path containing segment timings."""
    return audio_path.with_suffix(audio_path.suffix + ".segments.json")


def load_cached_timed_segments(audio_path: Path) -> List[Dict[str, Any]]:
    """Load timing sidecar from cache if present and valid."""
    sidecar = timings_path_for_audio(audio_path)
    if not sidecar.exists():
        return []

    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except (OSError, json.JSONDecodeError) as err:
        logger.warning(f"Failed to read timing cache {sidecar.name}: {err}")
    return []


def save_cached_timed_segments(audio_path: Path, timed_segments: List[Dict[str, Any]]) -> None:
    """Persist timing sidecar for cached audio file."""
    sidecar = timings_path_for_audio(audio_path)
    try:
        sidecar.write_text(
            json.dumps(timed_segments, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
    except OSError as err:
        logger.warning(f"Failed to write timing cache {sidecar.name}: {err}")


def rebuild_mixed_timed_segments(
    segments: List[Dict[str, Any]],
    word_duration_ms: int = 120,
    pause_ms: int = 50,
) -> List[Dict[str, Any]]:
    """Reconstruct fallback timings for mixed-mode cache when sidecar is missing."""
    cursor = 0
    rebuilt: List[Dict[str, Any]] = []

    for segment in segments:
        duration = max(1, len((segment.get("text") or "").split())) * word_duration_ms
        rebuilt.append(
            {
                "text": segment.get("text", ""),
                "language": segment.get("language", "ru-RU"),
                "start_ms": cursor,
                "end_ms": cursor + duration,
            }
        )
        cursor += duration + pause_ms

    return rebuilt


def resolve_cached_audio_path(audio_dir: Path, cache_hash: str, format: str) -> Tuple[Path, str]:
    """Resolve deterministic cache audio filename/path from hash and format."""
    ext = {"mp3": "mp3", "oggopus": "ogg", "lpcm": "wav"}.get(format, "mp3")
    filename = f"CACHE_{cache_hash[:16]}.{ext}"
    return audio_dir / filename, filename


def get_cached_audio_if_exists(
    *,
    cached_path: Path,
    cached_filename: str,
    language: str,
    sanitized_text: str,
    voice_ru: str,
    voice_en: str,
    prepare_segments_func: Callable[[str, str, str, str], List[Dict[str, Any]]],
) -> Optional[Tuple[Path, str, List[Dict[str, Any]]]]:
    """Return cached audio tuple if available, rebuilding mixed timings when necessary."""
    if not (cached_path.exists() and cached_path.stat().st_size > 0):
        return None

    logger.info(f"✅ Cache hit: {cached_filename} (skip Yandex synthesis)")
    cached_segments = load_cached_timed_segments(cached_path)
    if not cached_segments and language == "mixed":
        logger.warning("Cache hit without timing metadata for mixed mode; rebuilding segments from detector")
        rebuilt = prepare_segments_func(sanitized_text, language, voice_ru, voice_en)
        cached_segments = rebuild_mixed_timed_segments(rebuilt)
        save_cached_timed_segments(cached_path, cached_segments)

    return cached_path, cached_filename, cached_segments

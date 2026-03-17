"""Text segmentation service for synthesis pipeline."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Sequence

from loguru import logger

from ..exceptions import ValidationError


_MIXED_MIN_SEGMENT_CHARS_FLOOR = 50


def _merge_adjacent_segments(segments: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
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


def _is_special_short_english_term(segment_text: str, loanwords: Sequence[str]) -> bool:
    """Return True for short EN terms that should keep EN voice switch."""
    normalized = re.sub(r"[^A-Za-z]", "", (segment_text or "")).lower()
    if not normalized:
        return False

    if normalized in {"hi", "hello"}:
        return True

    if normalized in loanwords:
        return True

    compact = re.sub(r"[\s.]", "", segment_text or "")
    return bool(re.fullmatch(r"[A-Z]{2,6}", compact))


def _smooth_mixed_segments(
    segments: Sequence[Dict[str, Any]],
    *,
    min_mixed_en_segment_chars: int,
    loanwords: Sequence[str],
) -> List[Dict[str, Any]]:
    """Collapse very short EN inserts into RU context to avoid choppy mixed speech."""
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
            if len(letters_only) < min_mixed_en_segment_chars and not _is_special_short_english_term(
                seg_text, loanwords
            ):
                seg_lang = "ru-RU"
                collapsed_count += 1

        adjusted.append({"text": seg_text, "language": seg_lang})

    merged = _merge_adjacent_segments(adjusted)
    if collapsed_count:
        logger.info(f"Mixed smoothing: collapsed {collapsed_count} short EN segment(s) into RU")
    return merged


def prepare_segments(
    *,
    text: str,
    language: str,
    language_detector: Any,
    split_text_func: Any,
    mixed_segment_limit: int,
    min_mixed_en_segment_chars: int,
) -> List[Dict[str, Any]]:
    """Prepare synthesis segments for mixed and single-language modes."""
    if language == "mixed":
        # First apply coarse chunking so mixed-mode detection works on natural blocks,
        # not on an effectively unbounded raw string.
        coarse_chunks = split_text_func(text)
        raw_segments: List[Dict[str, Any]] = []
        for chunk in coarse_chunks:
            raw_segments.extend(language_detector.detect_segments(chunk))

        effective_min_en_chars = max(min_mixed_en_segment_chars, _MIXED_MIN_SEGMENT_CHARS_FLOOR)
        segments = _smooth_mixed_segments(
            raw_segments,
            min_mixed_en_segment_chars=effective_min_en_chars,
            loanwords=getattr(language_detector, "LOANWORDS", ()),
        )
        if len(segments) > mixed_segment_limit:
            raise ValidationError(
                f"Слишком много переключений языков (лимит {mixed_segment_limit} сегментов). "
                "Упростите текст или сократите микс."
            )
        ru_count = sum(1 for s in segments if s["language"] == "ru-RU")
        en_count = sum(1 for s in segments if s["language"] == "en-US")
        logger.info(f"Detected {len(segments)} segments: {ru_count} RU, {en_count} EN")
        return segments

    chunks = split_text_func(text)
    return [{"text": chunk, "language": language} for chunk in chunks]

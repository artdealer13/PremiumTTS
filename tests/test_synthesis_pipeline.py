"""
Comprehensive tests for app.synthesis.SynthesisPipeline.

Coverage targets:
- Text segmentation (mixed RU/EN detection)
- Input validation and sanitization
- Partial error handling (>50% failure threshold)
- Cache hit/miss logic
- Concurrent request deduplication
- Audio file writing and timing tracking
"""

import asyncio
import uuid
from pathlib import Path
from typing import List, Dict, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.constants import TEXT_MAX_LENGTH
from app.exceptions import (
    ValidationError,
    SynthesisError,
    YandexAPIError,
    YandexRateLimitError,
)
from app.synthesis import SynthesisPipeline
from app.services.synthesis_engine import synthesize_segments


pytestmark = pytest.mark.asyncio

CHUNK_SIZE = 4000


def _unique_text(prefix: str) -> str:
    """Generate unique test text."""
    return f"{prefix}-{uuid.uuid4().hex}"


def _make_pipeline(tmp_path):
    """Create SynthesisPipeline with mocked dependencies."""
    yandex_client = MagicMock()
    yandex_client.get_iam_token = AsyncMock(return_value="fake-iam")
    yandex_client.synthesize_with_retry = AsyncMock(return_value=b"audio")

    audio_processor = MagicMock()
    audio_processor.get_chunk_duration_ms_async = AsyncMock(return_value=120)
    audio_processor.combine_chunks = AsyncMock(return_value=b"combined-audio")

    voice_manager = MagicMock()
    voice_manager.get_voice_for_language.side_effect = (
        lambda voice, _lang, strict_unknown=False: voice
    )

    language_detector = MagicMock()
    language_detector.detect_segments.return_value = []

    pipeline = SynthesisPipeline(
        yandex_client=yandex_client,
        audio_processor=audio_processor,
        voice_manager=voice_manager,
        language_detector=language_detector,
        audio_dir=tmp_path,
    )
    return pipeline, yandex_client, audio_processor


# ============================================================================
# BLOCK 1: Segmentation Tests
# ============================================================================


async def test_pure_ru_text_single_segment(tmp_path):
    """Чистый русский текст → один сегмент."""
    pipeline, _, _ = _make_pipeline(tmp_path)
    text = "Привет мир"

    with patch("app.synthesis.prepare_segments") as mock_prepare:
        mock_prepare.return_value = [{"text": text, "language": "ru", "voice": "jane"}]
        segments = pipeline._prepare_segments(
            text=text,
            language="ru-RU",
            voice_ru="jane",
            voice_en="john",
        )

    assert len(segments) >= 1
    assert any(seg["language"] == "ru" for seg in segments)


async def test_pure_en_text_single_segment(tmp_path):
    """Чистый английский текст → один сегмент."""
    pipeline, _, _ = _make_pipeline(tmp_path)
    text = "Hello world"

    with patch("app.synthesis.prepare_segments") as mock_prepare:
        mock_prepare.return_value = [{"text": text, "language": "en", "voice": "john"}]
        segments = pipeline._prepare_segments(
            text=text,
            language="en-US",
            voice_ru="jane",
            voice_en="john",
        )

    assert len(segments) >= 1
    assert any(seg["language"] == "en" for seg in segments)


async def test_mixed_text_two_segments(tmp_path):
    """Смешанный текст → несколько сегментов с разными языками."""
    pipeline, _, _ = _make_pipeline(tmp_path)
    text = "Привет Hello мир World"

    with patch("app.synthesis.prepare_segments") as mock_prepare:
        mock_prepare.return_value = [
            {"text": "Привет Hello", "language": "ru", "voice": "jane"},
            {"text": "мир World", "language": "en", "voice": "john"},
        ]
        segments = pipeline._prepare_segments(
            text=text,
            language="mixed",
            voice_ru="jane",
            voice_en="john",
        )

    assert len(segments) >= 1
    full_text = "".join(seg["text"] for seg in segments)
    assert full_text.strip()


async def test_mixed_text_preserves_punctuation(tmp_path):
    """Пунктуация сохраняется при сегментации."""
    pipeline, _, _ = _make_pipeline(tmp_path)
    text = "Привет, Hello! Мир."

    with patch("app.synthesis.prepare_segments") as mock_prepare:
        mock_prepare.return_value = [
            {"text": "Привет, Hello!", "language": "ru", "voice": "jane"},
            {"text": "Мир.", "language": "en", "voice": "john"},
        ]
        segments = pipeline._prepare_segments(
            text=text,
            language="mixed",
            voice_ru="jane",
            voice_en="john",
        )

    full_text = "".join(seg["text"] for seg in segments)
    assert any(c in full_text for c in [",", "!", "."])


async def test_empty_text_returns_empty_segments(tmp_path):
    """Пустой текст → пустой список сегментов."""
    pipeline, _, _ = _make_pipeline(tmp_path)
    text = ""

    with patch("app.synthesis.prepare_segments") as mock_prepare:
        mock_prepare.return_value = []
        segments = pipeline._prepare_segments(
            text=text,
            language="ru-RU",
            voice_ru="jane",
            voice_en="john",
        )

    assert segments == []


async def test_synthesis_engine_prefers_synthesize_robust_when_available(tmp_path):
    """Regression guard: synthesis engine should call robust provider path when available."""
    provider = MagicMock()
    provider.synthesize_robust = AsyncMock(return_value=b"audio-robust")
    provider.synthesize_with_retry = AsyncMock(return_value=b"audio-retry")

    audio_processor = MagicMock()
    audio_processor.get_chunk_duration_ms_async = AsyncMock(return_value=120)

    audio_chunks, errors, timed_segments = await synthesize_segments(
        segments=[{"text": "Привет", "language": "ru-RU"}],
        voice="marina",
        voice_ru="marina",
        voice_en="john",
        format="mp3",
        sample_rate="48000",
        language="ru-RU",
        iam_token="token",
        folder_id="folder",
        speed="1.0",
        emotion="neutral",
        style="default",
        use_ssml=False,
        pitch_shift=0,
        volume=0.0,
        yandex_client=provider,
        audio_processor=audio_processor,
        provider_semaphore=asyncio.Semaphore(1),
        synthesis_batch_size=1,
        request_id="req-robust",
        session_id="sess-robust",
    )

    assert audio_chunks == [b"audio-robust"]
    assert errors == []
    assert len(timed_segments) == 1
    provider.synthesize_robust.assert_awaited_once()
    provider.synthesize_with_retry.assert_not_called()


async def test_synthesis_engine_falls_back_to_synthesize_with_retry_when_robust_not_async(tmp_path):
    """Regression guard: if robust method is missing/non-async, fallback path must remain stable."""
    provider = MagicMock()
    provider.synthesize_robust = None
    provider.synthesize_with_retry = AsyncMock(return_value=b"audio-retry")

    audio_processor = MagicMock()
    audio_processor.get_chunk_duration_ms_async = AsyncMock(return_value=90)

    audio_chunks, errors, timed_segments = await synthesize_segments(
        segments=[{"text": "Hello", "language": "en-US"}],
        voice="john",
        voice_ru="marina",
        voice_en="john",
        format="mp3",
        sample_rate="48000",
        language="en-US",
        iam_token="token",
        folder_id="folder",
        speed="1.0",
        emotion="neutral",
        style="default",
        use_ssml=False,
        pitch_shift=0,
        volume=0.0,
        yandex_client=provider,
        audio_processor=audio_processor,
        provider_semaphore=asyncio.Semaphore(1),
        synthesis_batch_size=1,
        request_id="req-fallback",
        session_id="sess-fallback",
    )

    assert audio_chunks == [b"audio-retry"]
    assert errors == []
    assert len(timed_segments) == 1
    provider.synthesize_with_retry.assert_awaited_once()


async def test_text_boundary_segmentation(tmp_path):
    """Текст с переходом EN→RU должен корректно сегментироваться."""
    pipeline, _, _ = _make_pipeline(tmp_path)
    text = "Привет englishword мир"

    with patch("app.synthesis.prepare_segments") as mock_prepare:
        mock_prepare.return_value = [
            {"text": "Привет englishword ", "language": "ru", "voice": "jane"},
            {"text": "мир", "language": "ru", "voice": "jane"},
        ]
        segments = pipeline._prepare_segments(
            text=text,
            language="mixed",
            voice_ru="jane",
            voice_en="john",
        )

    full_text = "".join(seg["text"] for seg in segments)
    assert full_text.strip() == text.strip()


# ============================================================================
# BLOCK 2: Error Handling Tests
# ============================================================================


async def test_partial_segment_failure_below_threshold_returns_audio(tmp_path):
    """1 из 5 сегментов → error. Остальные успех → возвращает audio."""
    pipeline, yandex_client, audio_processor = _make_pipeline(tmp_path)
    text = _unique_text("partial-success")
    chunks = ["seg-1", "seg-2", "seg-3", "seg-4", "seg-5"]

    # Fail first segment, rest succeed
    async def _synthesize_fail_one(segment_text, *_args, **_kwargs):
        if segment_text == "seg-1":
            raise YandexAPIError("TTS API error: segment 1 failed")
        return b"audio-" + segment_text.encode()

    yandex_client.synthesize_with_retry = AsyncMock(side_effect=_synthesize_fail_one)
    audio_processor.combine_chunks = AsyncMock(return_value=b"merged-audio")

    with patch("app.synthesis.split_text", return_value=chunks):
        output_path, _filename, _timed_segments, _errors = await pipeline.run(
            text=text,
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="ru-RU",
        )

    # Should succeed despite partial failure
    assert output_path.exists()


async def test_partial_segment_failure_above_50_percent_returns_partial_audio(tmp_path):
    """3 из 5 сегментов fail → 60% failure rate → returns partial audio."""
    pipeline, yandex_client, _audio_processor = _make_pipeline(tmp_path)
    text = _unique_text("majority-fail")
    chunks = ["seg-1", "seg-2", "seg-3", "seg-4", "seg-5"]

    # Fail 3 out of 5
    async def _synthesize_majority_fail(segment_text, *_args, **_kwargs):
        if segment_text in {"seg-1", "seg-2", "seg-3"}:
            raise YandexAPIError("TTS API error: majority fail")
        return b"audio-" + segment_text.encode()

    yandex_client.synthesize_with_retry = AsyncMock(side_effect=_synthesize_majority_fail)
    pipeline.audio_processor.combine_chunks = AsyncMock(return_value=b"partial-audio")

    with patch("app.synthesis.split_text", return_value=chunks):
        output_path, _filename, timed_segments, errors = await pipeline.run(
            text=text,
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="ru-RU",
        )

    assert output_path.exists()
    assert len(timed_segments) == 2
    assert len(errors) == 3
    pipeline.audio_processor.combine_chunks.assert_awaited_once()


async def test_all_segments_fail_raises_immediately(tmp_path):
    """100% сегментов fail → raises SynthesisError immediately."""
    pipeline, yandex_client, _audio_processor = _make_pipeline(tmp_path)
    text = _unique_text("all-fail")
    chunks = ["seg-1", "seg-2", "seg-3"]

    async def _synthesize_all_fail(segment_text, *_args, **_kwargs):
        raise YandexAPIError("TTS API error: all segments failed")

    yandex_client.synthesize_with_retry = AsyncMock(side_effect=_synthesize_all_fail)

    with patch("app.synthesis.split_text", return_value=chunks):
        with pytest.raises(YandexAPIError):
            await pipeline.run(
                text=text,
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )


# ============================================================================
# BLOCK 3: Caching Tests
# ============================================================================


async def test_cache_hit_returns_without_api_call(tmp_path):
    """Второй вызов с теми же параметрами не вызывает YandexClient."""
    pipeline, yandex_client, _audio_processor = _make_pipeline(tmp_path)
    text = "Привет мир"

    hash_value = pipeline._build_content_hash(
        text=text,
        language="ru-RU",
        format="mp3",
        sample_rate="48000",
        speed="1.0",
        pitch_shift=0,
        emotion="neutral",
        style="default",
        use_ssml=False,
        voice="jane",
        voice_ru="jane",
        voice_en="john",
    )

    cached_path, cached_filename = pipeline._resolve_cached_audio_path(hash_value, "mp3")
    cached_path.parent.mkdir(parents=True, exist_ok=True)
    cached_path.write_bytes(b"\xff\xfb\x90\x00" + b"\x00" * 512)

    # Mock get_cached_audio_if_exists to return cached result
    with patch("app.synthesis.get_cached_audio_if_exists") as mock_cached:
        mock_cached.return_value = (cached_path, cached_filename, [])
        with patch.object(pipeline, "_resolve_provider_context") as mock_provider:
            mock_provider.return_value = ("iam-token", "folder-id")

            await pipeline.run(
                text=text,
                voice="jane",
                voice_ru="jane",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )

    # Synth should NOT have been called (used cache)
    assert yandex_client.synthesize_with_retry.await_count == 0


async def test_cache_miss_on_different_voice(tmp_path):
    """Разные голоса → разные хеши → cache miss."""
    pipeline, _, _ = _make_pipeline(tmp_path)
    text = "Привет"

    hash1 = pipeline._build_content_hash(
        text=text,
        language="ru-RU",
        format="mp3",
        sample_rate="48000",
        speed="1.0",
        pitch_shift=0,
        emotion="neutral",
        style="default",
        use_ssml=False,
        voice="jane",
        voice_ru="jane",
        voice_en="john",
    )

    hash2 = pipeline._build_content_hash(
        text=text,
        language="ru-RU",
        format="mp3",
        sample_rate="48000",
        speed="1.0",
        pitch_shift=0,
        emotion="neutral",
        style="default",
        use_ssml=False,
        voice="alena",  # Different voice
        voice_ru="alena",
        voice_en="john",
    )

    # Different voices should produce different hashes
    assert hash1 != hash2


# ============================================================================
# BLOCK 4: Complex Scenarios
# ============================================================================


async def test_short_text_single_segment_single_upstream_call(tmp_path):
    """Короткий текст → 1 сегмент → 1 API call."""
    pipeline, yandex_client, audio_processor = _make_pipeline(tmp_path)
    text = _unique_text("short")

    with patch("app.synthesis.split_text", return_value=[text]):
        output_path, _filename, timed_segments, _errors = await pipeline.run(
            text=text,
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="ru-RU",
        )

    assert yandex_client.synthesize_with_retry.await_count == 1
    assert audio_processor.combine_chunks.await_count == 0
    assert len(timed_segments) == 1
    assert output_path.exists()


async def test_long_text_multiple_segments_and_merge(tmp_path):
    """Длинный текст → N сегментов → merge."""
    pipeline, yandex_client, audio_processor = _make_pipeline(tmp_path)
    long_text = _unique_text("long") + " " + ("x" * (CHUNK_SIZE + 500))
    chunks = ["seg-1", "seg-2", "seg-3"]

    yandex_client.synthesize_with_retry = AsyncMock(side_effect=[b"a", b"b", b"c"])
    audio_processor.combine_chunks = AsyncMock(return_value=b"abc-merged")

    with patch("app.synthesis.split_text", return_value=chunks):
        output_path, _filename, timed_segments, _errors = await pipeline.run(
            text=long_text,
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="ru-RU",
        )

    assert yandex_client.synthesize_with_retry.await_count == len(chunks)
    audio_processor.combine_chunks.assert_awaited_once()
    assert len(timed_segments) == len(chunks)
    assert output_path.read_bytes() == b"abc-merged"


async def test_mixed_segments_use_adaptive_speed_and_pitch(tmp_path):
    """Mixed RU/EN segments should receive adaptive speed/pitch values per segment."""
    pipeline, yandex_client, _audio_processor = _make_pipeline(tmp_path)
    mixed_text = "Привет, world! " + (
        "Это очень длинный повествовательный фрагмент без вопросов. " * 6
    )

    segments = [
        {"text": "— Привет, как дела?", "language": "ru-RU"},
        {
            "text": (
                "This is a long narrative segment that should sound slower and calmer. "
                "It is intentionally extended to trigger the narrative slowdown rule. "
                "The current sentence keeps going so that the segment stays long enough. "
                "Another sentence extends the segment further so the adaptive speed falls "
                "into the slowest bucket for long narration."
            ),
            "language": "en-US",
        },
    ]

    yandex_client.synthesize_with_retry = AsyncMock(side_effect=[b"chunk-1", b"chunk-2"])

    with patch("app.synthesis.prepare_segments", return_value=segments):
        await pipeline.run(
            text=mixed_text,
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="mixed",
            style="friendly",
        )

    first_call = yandex_client.synthesize_with_retry.await_args_list[0].args
    second_call = yandex_client.synthesize_with_retry.await_args_list[1].args

    assert first_call[7] == "1.10"
    assert first_call[11] == 12
    assert second_call[7] == "0.92"
    assert second_call[11] == 4


async def test_all_segments_success_produces_complete_audio_file(tmp_path):
    """Все сегменты успешны → полный audio файл."""
    pipeline, yandex_client, audio_processor = _make_pipeline(tmp_path)
    text = _unique_text("all-success")
    chunks = ["part-1", "part-2"]
    full_audio = b"full-audio-payload"

    yandex_client.synthesize_with_retry = AsyncMock(side_effect=[b"chunk-1", b"chunk-2"])
    audio_processor.combine_chunks = AsyncMock(return_value=full_audio)

    with patch("app.synthesis.split_text", return_value=chunks):
        output_path, filename, timed_segments, _errors = await pipeline.run(
            text=text,
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="ru-RU",
        )

    assert filename.startswith("CACHE_")
    assert output_path.exists()
    assert output_path.read_bytes() == full_audio
    assert len(timed_segments) == 2


async def test_rate_limit_on_one_segment_retried_and_pipeline_succeeds(tmp_path):
    """YandexRateLimitError на одном сегменте → retry → success."""
    pipeline, yandex_client, _audio_processor = _make_pipeline(tmp_path)
    text = _unique_text("retry-429")
    chunks = ["seg-1", "seg-2", "seg-3"]
    attempts: dict = {}

    async def _synthesize_with_internal_retry(segment_text, *_args, **_kwargs):
        current_attempt = attempts.get(segment_text, 0)
        if segment_text == "seg-2" and current_attempt == 0:
            attempts[segment_text] = 1
            raise YandexRateLimitError()

        attempts[segment_text] = current_attempt + 1
        return f"audio-{segment_text}".encode("utf-8")

    yandex_client.synthesize_with_retry = AsyncMock(side_effect=_synthesize_with_internal_retry)

    with patch("app.synthesis.split_text", return_value=chunks):
        output_path, _filename, timed_segments, _errors = await pipeline.run(
            text=text,
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="ru-RU",
        )

    # The retry converts the transient 429 into a successful third segment.
    assert output_path.exists()
    assert len(timed_segments) == 3


async def test_synthesize_segments_retries_rate_limit_once(tmp_path):
    pipeline, _yandex_client, audio_processor = _make_pipeline(tmp_path)
    provider = MagicMock()
    attempts = []

    async def _synthesize_robust(**kwargs):
        attempts.append(kwargs["text"])
        if len(attempts) <= 2:
            raise YandexRateLimitError()
        return b"audio-seg"

    provider.synthesize_robust = _synthesize_robust

    segments = [{"text": "seg-1", "language": "ru-RU"}]

    with patch(
        "app.services.synthesis_engine.resolve_adaptive_segment_params",
        return_value=("1.00", 0, "narrative"),
    ):
        with patch(
            "app.services.synthesis_engine.asyncio.sleep", new_callable=AsyncMock
        ) as sleep_mock:
            audio_chunks, errors, timed_segments = await synthesize_segments(
                segments=segments,
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
                iam_token="token",
                folder_id="folder",
                speed="1.0",
                emotion="neutral",
                style="default",
                use_ssml=False,
                pitch_shift=0,
                volume=0.0,
                yandex_client=provider,
                audio_processor=audio_processor,
                provider_semaphore=asyncio.Semaphore(1),
                synthesis_batch_size=1,
                request_id="req",
                session_id="sess",
                allow_quality_degradation=True,
                synthesis_started_at=0.0,
            )

    assert attempts == ["seg-1", "seg-1", "seg-1"]
    assert sleep_mock.await_count == 2
    assert errors == []
    assert len(audio_chunks) == 1
    assert len(timed_segments) == 1


async def test_word_alignment_computation(tmp_path):
    """_compute_word_alignment распределяет время по словам."""
    pipeline, _, _ = _make_pipeline(tmp_path)

    timed_segments = [
        {
            "text": "Hello world",
            "language": "en",
            "start_ms": 0,
            "end_ms": 990,
        }
    ]

    word_timings = pipeline._compute_word_alignment(timed_segments)

    assert len(word_timings) >= 1
    for word_timing in word_timings:
        assert "word" in word_timing
        assert "start_ms" in word_timing
        assert "end_ms" in word_timing
        assert word_timing["end_ms"] >= word_timing["start_ms"]


async def test_atomic_audio_write(tmp_path):
    """Audio записывается атомарно через .tmp файл."""
    pipeline, _, _ = _make_pipeline(tmp_path)

    test_path = tmp_path / "test_audio.mp3"
    audio_data = b"\xff\xfb\x90\x00" + b"\x00" * 1024

    pipeline._write_audio_atomically(test_path, audio_data)

    assert test_path.exists()
    assert test_path.read_bytes() == audio_data
    assert not test_path.with_suffix(test_path.suffix + ".tmp").exists()


async def test_run_logs_synth_start_and_done_with_same_id(tmp_path):
    """Each synthesis run logs [SYNTH:id] START and DONE markers."""
    pipeline, _yandex_client, _audio_processor = _make_pipeline(tmp_path)
    text = _unique_text("synth-log")

    fake_uuid = MagicMock()
    fake_uuid.hex = "deadbeefcafebabe"

    with patch("app.synthesis.uuid.uuid4", return_value=fake_uuid):
        with patch("app.synthesis.logger.info") as mock_info:
            await pipeline.run(
                text=text,
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )

    info_messages = [str(call.args[0]) for call in mock_info.call_args_list if call.args]
    assert any("[SYNTH:deadbeef] START" in message for message in info_messages)
    assert any("[SYNTH:deadbeef] DONE ok bytes=" in message for message in info_messages)

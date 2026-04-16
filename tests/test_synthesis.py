"""Unit tests for SynthesisPipeline — конвейер синтеза (чистая логика)."""

import asyncio
import sys
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.synthesis import SynthesisPipeline
from app.exceptions import ValidationError, YandexAuthError, SynthesisError
from app.voice_manager import VoiceManager
from app.services.audio_merger import SynthesisMergeError


def _mock_yandex():
    m = MagicMock()
    m.get_iam_token = AsyncMock(return_value="fake_token")
    m.synthesize = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 200)
    m.synthesize_with_retry = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 200)
    return m


def _mock_audio_processor():
    m = MagicMock()
    m.combine_chunks = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 400)
    m.get_chunk_duration_ms = MagicMock(return_value=2000)  # Mock 2 seconds per chunk
    m.get_chunk_duration_ms_async = AsyncMock(return_value=2000)
    return m


def _mock_voice_manager():
    m = MagicMock()
    m.get_voice_for_language = (
        lambda v, lang, strict_unknown=False: v if v in ("oksana", "john", "lea") else "john"
    )
    return m


def _mock_language_detector():
    m = MagicMock()
    m.detect_segments = MagicMock(
        return_value=[
            {"text": "Привет", "language": "ru-RU"},
            {"text": "Hello", "language": "en-US"},
        ]
    )
    return m


class TestSynthesisPipeline(unittest.TestCase):
    """SynthesisPipeline с моками — без реального Yandex."""

    def setUp(self):
        self._test_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._test_loop)
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.pipeline = SynthesisPipeline(
            yandex_client=_mock_yandex(),
            audio_processor=_mock_audio_processor(),
            voice_manager=_mock_voice_manager(),
            language_detector=_mock_language_detector(),
            audio_dir=self.tmp_dir,
        )

    def tearDown(self):
        import shutil

        if self.tmp_dir.exists():
            shutil.rmtree(self.tmp_dir)
        if hasattr(self, "_test_loop"):
            try:
                self._test_loop.close()
            except Exception:
                pass
            asyncio.set_event_loop(None)

    def _run(self, coro):
        return self._test_loop.run_until_complete(coro)

    def test_run_returns_path_and_filename(self):
        """Успешный синтез возвращает (path, filename)."""
        path, filename, _, _ = self._run(
            self.pipeline.run(
                text="Привет",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )
        )
        self.assertIsInstance(path, Path)
        self.assertTrue(path.exists())
        self.assertIn(".mp3", filename)
        self.assertTrue(filename.startswith("CACHE_"))

    def test_run_emits_progress_events_when_callback_provided(self):
        """Pipeline should emit chunk/progress/finished events for SSE consumers."""
        events = []

        def on_progress(event):
            events.append(event)

        self._run(
            self.pipeline.run(
                text="Привет мир. Это тест прогресса.",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
                request_id="req-progress-1",
                progress_callback=on_progress,
            )
        )

        chunk_events = [e for e in events if e.get("event") == "chunk_done"]
        progress_events = [e for e in events if e.get("event") == "progress"]
        finished_events = [e for e in events if e.get("event") == "finished"]

        self.assertGreaterEqual(len(chunk_events), 1)
        self.assertGreaterEqual(len(progress_events), 1)
        self.assertEqual(len(finished_events), 1)
        self.assertEqual(finished_events[0].get("request_id"), "req-progress-1")

    def test_run_emits_finished_on_cache_hit(self):
        """Cache hit should still notify subscribers with finished event."""
        events = []

        def on_progress(event):
            events.append(event)

        payload = dict(
            text="cache-me",
            voice="oksana",
            voice_ru="oksana",
            voice_en="john",
            format="mp3",
            sample_rate="48000",
            language="ru-RU",
        )

        self._run(self.pipeline.run(**payload))
        self._run(
            self.pipeline.run(
                **payload,
                request_id="req-cache-1",
                progress_callback=on_progress,
            )
        )

        finished_events = [e for e in events if e.get("event") == "finished"]
        self.assertEqual(len(finished_events), 1)
        self.assertEqual(finished_events[0].get("request_id"), "req-cache-1")

    def test_run_empty_text_raises_validation_error(self):
        """Пустой текст → ValidationError."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="   ",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )
        self.assertEqual(ctx.exception.http_status, 400)

    def test_run_text_too_long_raises_validation_error(self):
        """Текст > 50_000 символов → ValidationError."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="x" * 50_001,
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )
        self.assertIn("50", ctx.exception.user_message)

    def test_run_invalid_format_raises_validation_error(self):
        """Неверный формат → ValidationError."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="Hi",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="invalid",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )
        self.assertEqual(ctx.exception.http_status, 400)

    def test_run_mixed_calls_language_detector(self):
        """Mixed mode вызывает language_detector.detect_segments."""
        path, _, _, _ = self._run(
            self.pipeline.run(
                text="Привет Hello",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="mixed",
            )
        )
        self.pipeline.language_detector.detect_segments.assert_called_once_with("Привет Hello")
        self.assertTrue(path.exists())

    def test_run_mixed_too_many_segments_raises_validation_error(self):
        """Mixed с >100 сегментами → ValidationError."""
        long_en_token = "engword_" + ("x" * 60)
        alternating_segments = [
            {
                "text": f"рус{i}" if i % 2 == 0 else f"{long_en_token}_{i}",
                "language": "ru-RU" if i % 2 == 0 else "en-US",
            }
            for i in range(101)
        ]
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=alternating_segments
        )
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="x",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="mixed",
                )
            )
        self.assertIn("100", ctx.exception.user_message)

    def test_mixed_mode_unknown_voice_en_raises(self):
        """Unknown mixed EN voice should raise ValidationError instead of fallback to john."""
        self.pipeline.voice_manager = VoiceManager()

        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="Привет Hello",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="alice",
                    format="mp3",
                    sample_rate="48000",
                    language="mixed",
                )
            )

        self.assertIn("Unknown voice alice for language en-US", ctx.exception.user_message)

    def test_mixed_mode_valid_voice_en_passes_through(self):
        """Valid mixed EN voice should pass through unchanged and not be rewritten to john."""
        manager = VoiceManager()
        manager.VOICE_MAP["en-US"]["alice"] = "alice"
        self.pipeline.voice_manager = manager

        self._run(
            self.pipeline.run(
                text="Привет Hello",
                voice="oksana",
                voice_ru="oksana",
                voice_en="alice",
                format="mp3",
                sample_rate="48000",
                language="mixed",
            )
        )

        used_voices = [
            call.args[1]
            for call in self.pipeline.yandex_client.synthesize_with_retry.call_args_list
        ]
        self.assertIn("alice", used_voices)

    def test_uses_synthesize_with_retry_not_synthesize(self):
        """Pipeline должен использовать synthesize_with_retry для надёжности."""
        # Verify that synthesize_with_retry exists and is called
        self.assertTrue(hasattr(self.pipeline.yandex_client, "synthesize_with_retry"))

        path, _, _, _ = self._run(
            self.pipeline.run(
                text="Test text",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )
        )

        # synthesize_with_retry should be called, not synthesize
        self.pipeline.yandex_client.synthesize_with_retry.assert_called()
        self.assertTrue(path.exists())

    def test_text_sanitizer_is_used(self):
        """Pipeline должен использовать TextSanitizer для валидации."""
        # Verify TextSanitizer is initialized
        from app.text_sanitizer import TextSanitizer

        self.assertIsInstance(self.pipeline.text_sanitizer, TextSanitizer)

    def test_run_delegates_validation_to_text_validator_service(self):
        """Pipeline should delegate input validation to app.services.text_validator."""

        @dataclass(frozen=True)
        class _ValidationResultStub:
            sanitized_text: str
            contains_ssml: bool

        with patch("app.synthesis.validate_and_sanitize_input") as mock_validate:
            mock_validate.return_value = _ValidationResultStub(
                sanitized_text="Привет",
                contains_ssml=False,
            )

            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )

        mock_validate.assert_called_once()

    def test_sanitized_text_used_in_mixed_mode(self):
        """В mixed mode должен использоваться sanitized текст."""
        # Test with text that has extra spaces
        text_with_spaces = "Привет    Hello  "

        path, _, _, _ = self._run(
            self.pipeline.run(
                text=text_with_spaces,
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="mixed",
            )
        )

        # detect_segments should be called with sanitized text (normalized spaces)
        called_text = self.pipeline.language_detector.detect_segments.call_args[0][0]
        # Sanitized text should not have multiple consecutive spaces
        self.assertNotIn("    ", called_text)
        self.assertTrue(path.exists())

    def test_run_delegates_segmentation_to_text_splitter_service(self):
        """Pipeline should call app.services.text_splitter.prepare_segments."""
        with patch("app.synthesis.prepare_segments") as mock_prepare:
            mock_prepare.return_value = [{"text": "Привет", "language": "ru-RU"}]

            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )

        mock_prepare.assert_called_once()

    def test_run_delegates_segment_synthesis_to_synthesis_engine_service(self):
        """Pipeline should delegate provider batching to app.services.synthesis_engine."""
        with patch("app.synthesis.engine_synthesize_segments") as mock_engine:
            mock_engine.return_value = (
                [b"\xff\xfb\x90\x00" + b"\x00" * 200],
                [],
                [{"text": "Привет", "language": "ru-RU", "start_ms": 0, "end_ms": 2000}],
            )

            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )

        mock_engine.assert_called_once()

    def test_run_forwards_allow_quality_degradation_to_engine(self):
        """Pipeline should pass allow_quality_degradation and volume to synthesis engine."""
        with patch("app.synthesis.engine_synthesize_segments") as mock_engine:
            mock_engine.return_value = (
                [b"\xff\xfb\x90\x00" + b"\x00" * 200],
                [],
                [{"text": "Привет", "language": "ru-RU", "start_ms": 0, "end_ms": 2000}],
            )

            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                    allow_quality_degradation=False,
                    volume=2.5,
                )
            )

        self.assertFalse(mock_engine.call_args.kwargs["allow_quality_degradation"])
        self.assertEqual(mock_engine.call_args.kwargs["volume"], 2.5)

    def test_run_delegates_cache_hit_lookup_to_audio_cache_service(self):
        """Pipeline should query app.services.audio_cache before provider calls."""
        expected_path = self.tmp_dir / "CACHE_test.mp3"
        expected_result = (expected_path, "CACHE_test.mp3", [])

        with patch("app.synthesis.get_cached_audio_if_exists") as mock_cache_lookup:
            mock_cache_lookup.return_value = expected_result

            result = self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )

        mock_cache_lookup.assert_called_once()
        self.assertEqual(result, (expected_path, "CACHE_test.mp3", [], []))

    def test_run_delegates_audio_merge_to_audio_merger_service(self):
        """Pipeline should delegate chunk merge to app.services.audio_merger."""
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=[
                {"text": "Привет", "language": "ru-RU"},
                {"text": "Hello", "language": "en-US"},
            ]
        )

        with patch("app.synthesis.merge_audio_chunks") as mock_merge:
            mock_merge.return_value = b"\xff\xfb\x90\x00" + b"\x00" * 400

            self._run(
                self.pipeline.run(
                    text="Привет Hello",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="mixed",
                )
            )

        mock_merge.assert_called_once()

    def test_run_raises_on_ffmpeg_merge_failure_and_skips_cache_and_success_log(self):
        """ffmpeg merge error must fail request, skip cache write, and avoid success log."""
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=[
                {"text": "Привет", "language": "ru-RU"},
                {"text": "Hello", "language": "en-US"},
            ]
        )
        self.pipeline.audio_processor.combine_chunks = AsyncMock(
            side_effect=RuntimeError(
                "Decoding failed. ffmpeg returned error code: 183\n"
                "[mp3 @ 0x123] Failed to find two consecutive MPEG audio frames."
            )
        )

        with patch("app.synthesis.logger.info") as mock_info:
            with self.assertRaises(SynthesisMergeError):
                self._run(
                    self.pipeline.run(
                        text="Привет Hello",
                        voice="oksana",
                        voice_ru="oksana",
                        voice_en="john",
                        format="mp3",
                        sample_rate="48000",
                        language="mixed",
                    )
                )

        success_logs = [
            call
            for call in mock_info.call_args_list
            if call.args and "Synthesis complete" in str(call.args[0])
        ]
        self.assertEqual(success_logs, [])
        self.assertEqual(list(self.tmp_dir.glob("CACHE_*.mp3")), [])

    def test_audio_processor_combines_multiple_chunks(self):
        """Audio processor должен склеивать несколько chunks."""
        # Create a detector that returns 3 segments
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=[
                {"text": "Привет", "language": "ru-RU"},
                {"text": "Hello", "language": "en-US"},
                {"text": "Пока", "language": "ru-RU"},
            ]
        )

        path, _, _, _ = self._run(
            self.pipeline.run(
                text="Привет Hello Пока",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="mixed",
            )
        )

        # combine_chunks should be called because we have multiple segments
        self.pipeline.audio_processor.combine_chunks.assert_called_once()
        self.assertTrue(path.exists())

    def test_single_chunk_skips_combining(self):
        """Один chunk не должен вызывать combine_chunks."""
        path, _, _, _ = self._run(
            self.pipeline.run(
                text="Привет",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )
        )

        # combine_chunks should NOT be called for single chunk
        self.pipeline.audio_processor.combine_chunks.assert_not_called()
        self.assertTrue(path.exists())

    def test_run_invalid_language_raises_validation_error(self):
        """Неподдерживаемый язык должен падать на валидации (400)."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="Hello",
                    voice="john",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="de-DE",
                )
            )
        self.assertEqual(ctx.exception.http_status, 400)

    def test_run_invalid_speed_raises_validation_error(self):
        """Скорость вне диапазона должна падать на валидации (400)."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="Hello",
                    voice="john",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="en-US",
                    speed="4.5",
                )
            )
        self.assertEqual(ctx.exception.http_status, 400)
        self.assertIn("скорость", ctx.exception.user_message.lower())

    def test_run_invalid_emotion_raises_validation_error(self):
        """Неизвестная эмоция должна падать на валидации (400)."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                    emotion="angry",
                )
            )
        self.assertEqual(ctx.exception.http_status, 400)
        self.assertIn("эмоц", ctx.exception.user_message.lower())

    def test_run_invalid_style_raises_validation_error(self):
        """Unknown style/role should fail validation with 400."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                    style="cinematic",
                )
            )
        self.assertEqual(ctx.exception.http_status, 400)

    def test_run_forwards_style_and_ssml_to_client(self):
        """Pipeline should pass style and SSML flags down to Yandex client call."""
        self._run(
            self.pipeline.run(
                text="<speak>Привет</speak>",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
                style="friendly",
                use_ssml=True,
            )
        )

        args = self.pipeline.yandex_client.synthesize_with_retry.call_args[0]
        self.assertEqual(args[9], "friendly")
        self.assertTrue(args[10])

    def test_run_forwards_pitch_shift_to_client(self):
        """Pipeline should pass pitch_shift value down to Yandex client call."""
        self._run(
            self.pipeline.run(
                text="Привет",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
                pitch_shift=150,
            )
        )

        args = self.pipeline.yandex_client.synthesize_with_retry.call_args[0]
        self.assertEqual(args[11], 150)

    def test_run_invalid_pitch_shift_raises_validation_error(self):
        """Out-of-range pitch_shift should fail validation with 400."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                    pitch_shift=1501,
                )
            )
        self.assertEqual(ctx.exception.http_status, 400)
        self.assertIn("pitch_shift", ctx.exception.user_message)

    def test_run_non_mixed_normalizes_voice_by_language(self):
        """Для non-mixed режимов голос нормализуется VoiceManager-ом."""
        self._run(
            self.pipeline.run(
                text="Hello world",
                voice="unknown_voice",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="en-US",
            )
        )
        args = self.pipeline.yandex_client.synthesize_with_retry.call_args[0]
        self.assertEqual(args[1], "john")

    def test_content_hash_cache_skips_repeated_yandex_call(self):
        """Одинаковый текст+параметры должны браться из локального кэша."""
        first_path, first_filename, first_segments, _ = self._run(
            self.pipeline.run(
                text="Повторяемый текст",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )
        )
        first_calls = self.pipeline.yandex_client.synthesize_with_retry.call_count

        second_path, second_filename, second_segments, _ = self._run(
            self.pipeline.run(
                text="Повторяемый текст",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )
        )

        self.assertEqual(first_path, second_path)
        self.assertEqual(first_filename, second_filename)
        self.assertEqual(first_segments, second_segments)
        self.assertEqual(self.pipeline.yandex_client.synthesize_with_retry.call_count, first_calls)

    def test_inflight_dedup_skips_duplicate_parallel_synthesis(self):
        """Concurrent requests with same hash should trigger single provider call."""

        async def delayed_synthesis(*args, **kwargs):
            await asyncio.sleep(0.05)
            return b"\xff\xfb\x90\x00" + b"\x00" * 200

        self.pipeline.yandex_client.synthesize_with_retry = AsyncMock(side_effect=delayed_synthesis)

        async def run_parallel():
            params = dict(
                text="Параллельный запрос",
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="ru-RU",
            )
            return await asyncio.gather(self.pipeline.run(**params), self.pipeline.run(**params))

        results = self._run(run_parallel())

        self.assertEqual(self.pipeline.yandex_client.synthesize_with_retry.call_count, 1)
        self.assertEqual(results[0][1], results[1][1])

    def test_rebuild_mixed_timed_segments_is_deterministic(self):
        """Rebuilt mixed timings should keep deterministic monotonic windows."""
        rebuilt = self.pipeline._rebuild_mixed_timed_segments(
            [
                {"text": "Привет", "language": "ru-RU"},
                {"text": "Hello world", "language": "en-US"},
            ]
        )

        self.assertEqual(len(rebuilt), 2)
        self.assertEqual(rebuilt[0]["start_ms"], 0)
        self.assertEqual(rebuilt[0]["end_ms"], 120)
        self.assertEqual(rebuilt[1]["start_ms"], 170)
        self.assertEqual(rebuilt[1]["end_ms"], 410)

    def test_mixed_cache_hit_rebuilds_missing_timing_metadata(self):
        """On mixed cache hit without .segments.json, pipeline should rebuild and persist timings."""
        text = "Привет Hello"

        first_path, first_filename, _, _ = self._run(
            self.pipeline.run(
                text=text,
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="mixed",
            )
        )

        timings_path = self.pipeline._timings_path_for_audio(first_path)
        self.assertTrue(timings_path.exists())
        timings_path.unlink()
        self.assertFalse(timings_path.exists())

        second_path, second_filename, rebuilt_segments, _ = self._run(
            self.pipeline.run(
                text=text,
                voice="oksana",
                voice_ru="oksana",
                voice_en="john",
                format="mp3",
                sample_rate="48000",
                language="mixed",
            )
        )

        self.assertEqual(first_path, second_path)
        self.assertEqual(first_filename, second_filename)
        self.assertGreaterEqual(len(rebuilt_segments), 1)
        self.assertTrue(timings_path.exists())

        self.assertEqual(self.pipeline.yandex_client.synthesize_with_retry.call_count, 2)

    def test_mixed_short_non_term_en_segment_collapses_to_ru(self):
        """Короткое EN-вкрапление (<3) без спецтермина не должно переключать голос."""
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=[
                {"text": "Это", "language": "ru-RU"},
                {"text": "x", "language": "en-US"},
                {"text": "пример", "language": "ru-RU"},
            ]
        )

        segments = self.pipeline._prepare_segments(
            text="Это x пример",
            language="mixed",
            voice_ru="oksana",
            voice_en="john",
        )

        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["language"], "ru-RU")
        self.assertIn("x", segments[0]["text"])

    def test_mixed_short_special_term_keeps_en_switch(self):
        """Короткий спецтермин (AI/API) должен сохранять EN-сегмент."""
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=[
                {"text": "Это", "language": "ru-RU"},
                {"text": "AI", "language": "en-US"},
                {"text": "пример", "language": "ru-RU"},
            ]
        )

        segments = self.pipeline._prepare_segments(
            text="Это AI пример",
            language="mixed",
            voice_ru="oksana",
            voice_en="john",
        )

        langs = [s["language"] for s in segments]
        self.assertIn("en-US", langs)

    def test_mixed_short_greeting_keeps_en_switch(self):
        """Короткое приветствие Hi должно оставаться EN-сегментом."""
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=[
                {"text": "Hello", "language": "en-US"},
                {"text": "Привет", "language": "ru-RU"},
                {"text": "Hi", "language": "en-US"},
            ]
        )

        segments = self.pipeline._prepare_segments(
            text="Hello. Привет. Hi.",
            language="mixed",
            voice_ru="oksana",
            voice_en="john",
        )

        self.assertEqual([s["language"] for s in segments], ["en-US", "ru-RU", "en-US"])

    def test_mixed_micro_segments_are_compacted_for_synthesis(self):
        """Mixed micro-segments should be compacted into large synthesis segments (not word-level)."""
        micro_segments = []
        for i in range(102):
            if i % 2 == 0:
                micro_segments.append({"text": "рус", "language": "ru-RU"})
            else:
                micro_segments.append({"text": "api", "language": "en-US"})

        self.pipeline.language_detector.detect_segments = MagicMock(return_value=micro_segments)

        # Simulate log scenario: input around 1529 chars but detector returns 102 tiny spans.
        source_text = ("рус api " * 220)[:1529]
        segments = self.pipeline._prepare_segments(
            text=source_text,
            language="mixed",
            voice_ru="oksana",
            voice_en="john",
        )

        self.assertLessEqual(len(segments), 5)

    def test_handle_partial_synthesis_errors_raises_on_majority_failures(self):
        """If more than half segments fail, pipeline must escalate via mapped exception."""
        self.pipeline._map_errors_to_exception = MagicMock(side_effect=SynthesisError("boom"))

        with self.assertRaises(SynthesisError):
            self.pipeline._handle_partial_synthesis_errors(
                errors=["e1", "e2", "e3"],
                total_segments=5,
                successful_segments=2,
            )

        self.pipeline._map_errors_to_exception.assert_called_once_with(["e1", "e2", "e3"])

    def test_handle_partial_synthesis_errors_allows_minor_failures(self):
        """If failure ratio is <=50%, pipeline returns partial audio without escalation."""
        self.pipeline._map_errors_to_exception = MagicMock()

        self.pipeline._handle_partial_synthesis_errors(
            errors=["e1", "e2"],
            total_segments=5,
            successful_segments=3,
        )

        self.pipeline._map_errors_to_exception.assert_not_called()

    def test_handle_partial_synthesis_errors_no_errors_noop(self):
        """No errors means no exception mapping and no side effects."""
        self.pipeline._map_errors_to_exception = MagicMock()

        self.pipeline._handle_partial_synthesis_errors(
            errors=[],
            total_segments=3,
            successful_segments=3,
        )

        self.pipeline._map_errors_to_exception.assert_not_called()

    def test_build_degradation_message_returns_empty_for_no_reasons(self):
        self.assertEqual(self.pipeline.build_degradation_message(""), "")

    def test_build_degradation_message_returns_human_readable_message(self):
        message = self.pipeline.build_degradation_message("EMPTY_UTTERANCE,ROLE_REJECT")

        self.assertIn("Аудио создано", message)
        self.assertIn("безопасной адаптацией", message)
        self.assertIn("SSML", message)
        self.assertIn("роль", message)

    def test_run_propagates_auth_error_from_segment_failures(self):
        """Auth failure inside gather() must be surfaced as YandexAuthError (401), not 500."""
        self.pipeline.yandex_client.synthesize_with_retry = AsyncMock(side_effect=YandexAuthError())

        with self.assertRaises(YandexAuthError):
            self._run(
                self.pipeline.run(
                    text="Привет",
                    voice="oksana",
                    voice_ru="oksana",
                    voice_en="john",
                    format="mp3",
                    sample_rate="48000",
                    language="ru-RU",
                )
            )

    def test_resolve_provider_context_uses_api_key_without_iam_fetch(self):
        """With API key configured, pipeline should skip IAM token retrieval."""
        self.pipeline.yandex_client.needs_access_token = False
        with patch("app.synthesis.settings.yandex_api_key", "test_api_key"):
            iam_token, folder_id = self._run(
                self.pipeline._resolve_provider_context(self.pipeline.yandex_client)
            )

        self.assertEqual(iam_token, "")
        self.assertEqual(folder_id, "")
        self.pipeline.yandex_client.get_iam_token.assert_not_awaited()

    def test_resolve_provider_context_fetches_iam_without_api_key(self):
        """Without API key, pipeline should request IAM token from client."""
        self.pipeline._folder_id = "folder-123"

        with patch("app.synthesis.settings.yandex_api_key", ""):
            iam_token, folder_id = self._run(
                self.pipeline._resolve_provider_context(self.pipeline.yandex_client)
            )

        self.assertEqual(iam_token, "fake_token")
        self.assertEqual(folder_id, "folder-123")
        self.pipeline.yandex_client.get_iam_token.assert_awaited_once()

    def test_write_audio_atomically_writes_target_file(self):
        """Atomic helper should persist payload to target path on success."""
        target = self.tmp_dir / "atomic_ok.mp3"
        payload = b"abc123"

        self.pipeline._write_audio_atomically(target, payload)

        self.assertTrue(target.exists())
        self.assertEqual(target.read_bytes(), payload)

    def test_write_audio_atomically_cleans_tmp_on_replace_error(self):
        """Atomic helper must remove .tmp file if replace fails."""
        target = self.tmp_dir / "atomic_fail.mp3"
        tmp_path = target.with_suffix(target.suffix + ".tmp")

        with patch.object(Path, "replace", side_effect=OSError("replace failed")):
            with self.assertRaises(OSError):
                self.pipeline._write_audio_atomically(target, b"payload")

        self.assertFalse(tmp_path.exists())
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()

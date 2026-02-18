"""Unit tests for SynthesisPipeline — конвейер синтеза (чистая логика)."""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.synthesis import SynthesisPipeline
from app.exceptions import ValidationError, YandexAuthError, SynthesisError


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
    m.get_voice_for_language = lambda v, lang: v if v in ("oksana", "john", "lea") else "john"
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

    def _run(self, coro):
        return asyncio.run(coro)

    def test_run_returns_path_and_filename(self):
        """Успешный синтез возвращает (path, filename)."""
        path, filename, _ = self._run(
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
        self.assertIn("oksana", filename)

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
        path, _, _ = self._run(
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
        self.pipeline.language_detector.detect_segments = MagicMock(
            return_value=[{"text": "x", "language": "ru-RU"}] * 101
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

    def test_uses_synthesize_with_retry_not_synthesize(self):
        """Pipeline должен использовать synthesize_with_retry для надёжности."""
        # Verify that synthesize_with_retry exists and is called
        self.assertTrue(hasattr(self.pipeline.yandex_client, 'synthesize_with_retry'))
        
        path, _, _ = self._run(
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

    def test_sanitized_text_used_in_mixed_mode(self):
        """В mixed mode должен использоваться sanitized текст."""
        # Test with text that has extra spaces
        text_with_spaces = "Привет    Hello  "
        
        path, _, _ = self._run(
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
        
        path, _, _ = self._run(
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
        path, _, _ = self._run(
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


if __name__ == "__main__":
    unittest.main()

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
        path, filename = self._run(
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
        path, _ = self._run(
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


if __name__ == "__main__":
    unittest.main()

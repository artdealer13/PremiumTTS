"""Tests for audio processor fallback and robustness."""

import unittest
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.audio_processor import AudioProcessor
from pydub.exceptions import CouldntDecodeError
from app.exceptions import AudioProcessingError


class TestAudioProcessor(unittest.TestCase):
    def setUp(self):
        self.processor = AudioProcessor()

    def test_process_chunk_falls_back_on_decode_error(self):
        """If direct decode fails, processor should use temp-file fallback."""
        with patch(
            "app.audio_processor.AudioSegment.from_mp3", side_effect=CouldntDecodeError("bad mp3")
        ):
            with self.assertRaises(AudioProcessingError):
                self.processor.process_chunk(b"bad-bytes", 1, "mp3")

    def test_duration_uses_mutagen_fallback_when_ffmpeg_fails(self):
        class _Info:
            length = 1.75

        class _Parsed:
            info = _Info()

        with (
            patch.object(
                self.processor, "process_chunk", side_effect=AudioProcessingError("ffmpeg fail")
            ),
            patch("app.audio_processor.MutagenFile", return_value=_Parsed()),
        ):
            duration = self.processor.get_chunk_duration_ms(b"broken-mp3", "mp3")

        self.assertEqual(duration, 1750)

    def test_duration_returns_zero_when_all_fallbacks_fail(self):
        with (
            patch.object(
                self.processor, "process_chunk", side_effect=AudioProcessingError("ffmpeg fail")
            ),
            patch.object(self.processor, "_duration_via_mutagen", return_value=None),
            patch.object(self.processor, "_duration_via_pydub_temp", return_value=None),
            patch.object(self.processor, "_duration_via_wave", return_value=None),
        ):
            duration = self.processor.get_chunk_duration_ms(b"broken", "mp3")

        self.assertEqual(duration, 0)


if __name__ == "__main__":
    unittest.main()

"""Tests for audio processor fallback and robustness."""
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.audio_processor import AudioProcessor
from pydub.exceptions import CouldntDecodeError


class TestAudioProcessor(unittest.TestCase):
    def setUp(self):
        self.processor = AudioProcessor()

    def test_process_chunk_falls_back_on_decode_error(self):
        """If direct decode fails, processor should use temp-file fallback."""
        with patch("app.audio_processor.AudioSegment.from_mp3", side_effect=CouldntDecodeError("bad mp3")):
            with patch.object(self.processor, "_process_via_temp_file", return_value="ok") as fallback:
                result = self.processor.process_chunk(b"bad-bytes", 1, "mp3")
                self.assertEqual(result, "ok")
                fallback.assert_called_once()


if __name__ == "__main__":
    unittest.main()

"""Tests for app.constants — единый источник правды."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.constants import (
    TEXT_MAX_LENGTH,
    SEGMENT_LIMIT_MIXED,
    VALID_FORMATS,
    VALID_SAMPLE_RATES,
    SYNTHESIS_BATCH_SIZE,
)


class TestConstants(unittest.TestCase):
    """Константы — ожидаемые значения."""

    def test_text_max_length(self):
        self.assertEqual(TEXT_MAX_LENGTH, 50_000)

    def test_segment_limit_mixed(self):
        self.assertEqual(SEGMENT_LIMIT_MIXED, 100)

    def test_valid_formats(self):
        self.assertIn("mp3", VALID_FORMATS)
        self.assertIn("oggopus", VALID_FORMATS)
        self.assertIn("lpcm", VALID_FORMATS)
        self.assertEqual(len(VALID_FORMATS), 3)

    def test_valid_sample_rates(self):
        self.assertIn("48000", VALID_SAMPLE_RATES)
        self.assertIn("16000", VALID_SAMPLE_RATES)
        self.assertIn("8000", VALID_SAMPLE_RATES)

    def test_synthesis_batch_size(self):
        self.assertEqual(SYNTHESIS_BATCH_SIZE, 5)


if __name__ == "__main__":
    unittest.main()

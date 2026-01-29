"""Tests for typed exceptions — http_status, user_message."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.exceptions import (
    TTSAppError,
    ValidationError,
    YandexAuthError,
    YandexAPIError,
    SynthesisError,
    YandexTimeoutError,
)


class TestExceptions(unittest.TestCase):
    """Типизированные исключения — корректные http_status и user_message."""

    def test_validation_error(self):
        e = ValidationError("Text too long")
        self.assertEqual(e.http_status, 400)
        self.assertEqual(e.user_message, "Text too long")

    def test_yandex_auth_error(self):
        e = YandexAuthError()
        self.assertEqual(e.http_status, 401)
        self.assertIn("Yandex", e.user_message)
        self.assertIn("401", e.user_message)

    def test_yandex_api_error(self):
        e = YandexAPIError("TTS API error")
        self.assertEqual(e.http_status, 502)
        self.assertEqual(e.user_message, "TTS API error")

    def test_synthesis_error(self):
        e = SynthesisError("No audio chunks")
        self.assertEqual(e.http_status, 500)
        self.assertEqual(e.user_message, "No audio chunks")

    def test_yandex_timeout_error(self):
        e = YandexTimeoutError()
        self.assertEqual(e.http_status, 504)
        self.assertIn("время", e.user_message.lower())

    def test_tts_app_error_base(self):
        e = TTSAppError()
        self.assertEqual(e.http_status, 500)
        self.assertIn("ошибка", e.user_message.lower())


if __name__ == "__main__":
    unittest.main()

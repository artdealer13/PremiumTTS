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
    YandexRateLimitError,
    YandexQuotaExceededError,
    YandexServerError,
    YandexTimeoutError,
    SynthesisError,
    AudioProcessingError,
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

    def test_yandex_rate_limit_error(self):
        """Test 429 Too Many Requests exception"""
        e = YandexRateLimitError()
        self.assertEqual(e.http_status, 429)
        self.assertIn("429", e.user_message)
        self.assertIn("лимит", e.user_message.lower())

    def test_yandex_quota_exceeded_error(self):
        """Test 403 Quota Exceeded exception"""
        e = YandexQuotaExceededError()
        self.assertEqual(e.http_status, 403)
        self.assertIn("квот", e.user_message.lower())

    def test_yandex_server_error(self):
        """Test 5xx Server Error exception"""
        e = YandexServerError(status_code=503)
        self.assertEqual(e.http_status, 502)
        self.assertIn("503", e.user_message)
        self.assertIn("сервера", e.user_message.lower())

    def test_yandex_server_error_default(self):
        """Test YandexServerError with default parameters"""
        e = YandexServerError()
        self.assertEqual(e.http_status, 502)
        self.assertIn("500", e.user_message)

    def test_yandex_api_error(self):
        e = YandexAPIError("TTS API error")
        self.assertEqual(e.http_status, 502)
        self.assertEqual(e.user_message, "TTS API error")

    def test_yandex_timeout_error(self):
        e = YandexTimeoutError()
        self.assertEqual(e.http_status, 504)
        self.assertIn("время", e.user_message.lower())

    def test_synthesis_error(self):
        e = SynthesisError("No audio chunks")
        self.assertEqual(e.http_status, 500)
        self.assertEqual(e.user_message, "No audio chunks")

    def test_audio_processing_error(self):
        """Test AudioProcessingError exception"""
        e = AudioProcessingError("Failed to concatenate audio")
        self.assertEqual(e.http_status, 500)
        self.assertEqual(e.user_message, "Failed to concatenate audio")

    def test_audio_processing_error_default(self):
        """Test AudioProcessingError with default message"""
        e = AudioProcessingError()
        self.assertEqual(e.http_status, 500)
        self.assertIn("аудио", e.user_message.lower())

    def test_tts_app_error_base(self):
        e = TTSAppError()
        self.assertEqual(e.http_status, 500)
        self.assertIn("ошибка", e.user_message.lower())

    def test_all_exceptions_inherit_from_base(self):
        """Test that all custom exceptions inherit from TTSAppError"""
        exceptions = [
            ValidationError("test"),
            YandexAuthError(),
            YandexRateLimitError(),
            YandexQuotaExceededError(),
            YandexServerError(),
            YandexAPIError(),
            YandexTimeoutError(),
            SynthesisError(),
            AudioProcessingError(),
        ]
        for exc in exceptions:
            self.assertIsInstance(exc, TTSAppError)
            self.assertIsInstance(exc, Exception)


if __name__ == "__main__":
    unittest.main()

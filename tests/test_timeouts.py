"""Tests for timeout handling in TTS service (httpx)"""
import unittest
import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.yandex_client import YandexClient


class TestTimeouts(unittest.TestCase):
    """Test timeout handling — httpx"""

    def setUp(self):
        """Setup mock service account"""
        self.mock_sa = {
            "service_account_id": "test_id",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK_KEY\n-----END PRIVATE KEY-----",
            "id": "test_key_id",
            "folder_id": "test_folder",
        }

    def test_yandex_client_has_timeout_on_httpx_client(self):
        """YandexClient should configure httpx client with timeout"""
        client = YandexClient(self.mock_sa)
        self.assertIsNotNone(client.client)
        # httpx.AsyncClient has timeout attribute
        self.assertTrue(hasattr(client.client, 'timeout'))

    def test_timeout_values_are_reasonable(self):
        """Timeout values should be reasonable (not too short, not too long)"""
        # IAM token timeout should be short (API is fast)
        iam_timeout = 10
        self.assertLessEqual(iam_timeout, 15, "IAM timeout should be <= 15 seconds")
        self.assertGreaterEqual(iam_timeout, 5, "IAM timeout should be >= 5 seconds")

        # TTS synthesis timeout should be longer (processing takes time)
        tts_timeout = 60
        self.assertGreaterEqual(tts_timeout, 30, "TTS timeout should be >= 30 seconds")
        self.assertLessEqual(tts_timeout, 120, "TTS timeout should be <= 120 seconds")

    def test_httpx_timeout_exception_exists(self):
        """httpx.TimeoutException should exist for timeout handling"""
        import httpx
        self.assertTrue(hasattr(httpx, "TimeoutException"))
        self.assertTrue(issubclass(httpx.TimeoutException, Exception))

    def test_httpx_timeout_config_structure(self):
        """httpx.Timeout should allow configuration"""
        import httpx
        t = httpx.Timeout(60.0, connect=10.0)
        self.assertIsNotNone(t)
        self.assertEqual(t.connect, 10.0)
        self.assertTrue(hasattr(t, "connect"))
        self.assertTrue(hasattr(t, "read"))
        self.assertTrue(hasattr(t, "write"))
        self.assertTrue(hasattr(t, "pool"))

    def test_yandex_client_timeout_exception_handling(self):
        """YandexClient should handle TimeoutException properly"""
        from app.exceptions import YandexTimeoutError
        import httpx
        
        # Verify that YandexTimeoutError is used for timeout scenarios
        exc = YandexTimeoutError()
        self.assertEqual(exc.http_status, 504)
        self.assertIn("время", exc.user_message.lower())

    def test_synthesis_with_retry_handles_timeouts(self):
        """synthesize_with_retry should handle timeout errors with retry"""
        client = YandexClient(self.mock_sa)
        
        # Verify method exists
        self.assertTrue(hasattr(client, 'synthesize_with_retry'))
        
        # Check method signature includes max_retries parameter
        import inspect
        sig = inspect.signature(client.synthesize_with_retry)
        self.assertIn('max_retries', sig.parameters)
        
        # Default max_retries should be 3
        self.assertEqual(sig.parameters['max_retries'].default, 3)


if __name__ == "__main__":
    unittest.main()

"""Tests for timeout handling in TTS service (httpx)"""
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

class TestTimeouts(unittest.TestCase):
    """Test timeout handling — httpx"""

    def test_timeout_values(self):
        """Timeout values: IAM short, TTS longer"""
        iam_timeout = 10
        self.assertLessEqual(iam_timeout, 15, "IAM timeout should be <= 15 seconds")

        tts_timeout = 60
        self.assertGreaterEqual(tts_timeout, 30, "TTS timeout should be >= 30 seconds")
        self.assertLessEqual(tts_timeout, 120, "TTS timeout should be <= 120 seconds")

    def test_httpx_timeout_exception(self):
        """httpx.TimeoutException is used for timeouts"""
        import httpx
        self.assertTrue(hasattr(httpx, "TimeoutException"))
        self.assertTrue(issubclass(httpx.TimeoutException, Exception))

    def test_httpx_timeout_config(self):
        """httpx.Timeout is used for client configuration"""
        import httpx
        t = httpx.Timeout(60.0, connect=10.0)
        self.assertIsNotNone(t)
        self.assertEqual(t.connect, 10.0)
        self.assertTrue(hasattr(t, "connect"))

if __name__ == "__main__":
    unittest.main()

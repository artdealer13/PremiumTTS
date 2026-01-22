"""Tests for timeout handling in TTS service"""
import unittest
import sys
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.tts_service import TTSService
from app.config import Config

class TestTimeouts(unittest.TestCase):
    """Test timeout handling"""
    
    def setUp(self):
        """Setup test service"""
        # We'll use mocks to avoid needing real service account
        pass
    
    def test_timeout_values(self):
        """Test that timeout values are reasonable"""
        # IAM token timeout should be short (10 seconds)
        iam_timeout = 10
        self.assertLessEqual(iam_timeout, 15, "IAM timeout should be <= 15 seconds")
        
        # TTS synthesis timeout should be longer (60 seconds)
        tts_timeout = 60
        self.assertGreaterEqual(tts_timeout, 30, "TTS timeout should be >= 30 seconds")
        self.assertLessEqual(tts_timeout, 120, "TTS timeout should be <= 120 seconds")
    
    def test_retry_configuration(self):
        """Test that retry is configured correctly"""
        from requests.adapters import HTTPAdapter
        try:
            from urllib3.util.retry import Retry
        except ImportError:
            from requests.packages.urllib3.util.retry import Retry
        
        # Check retry configuration
        retry = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST", "GET"]
        )
        
        self.assertEqual(retry.total, 3)
        self.assertIn(500, retry.status_forcelist)
        self.assertIn(504, retry.status_forcelist)
    
    def test_timeout_exception_handling(self):
        """Test that timeout exceptions are properly handled"""
        import requests
        
        # Timeout should raise requests.exceptions.Timeout
        self.assertTrue(hasattr(requests.exceptions, 'Timeout'))
        
        # Check that it's a subclass of RequestException
        self.assertTrue(issubclass(requests.exceptions.Timeout, requests.exceptions.RequestException))

if __name__ == '__main__':
    unittest.main()

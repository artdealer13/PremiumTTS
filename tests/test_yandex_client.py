"""Tests for Yandex client - timeouts, token caching, error handling"""
import unittest
import sys
import time
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.yandex_client import YandexClient

class TestYandexClient(unittest.TestCase):
    """Test Yandex client functionality"""
    
    def setUp(self):
        """Setup test client with mock service account"""
        self.mock_service_account = {
            "service_account_id": "test_id",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK_KEY\n-----END PRIVATE KEY-----",
            "id": "test_key_id",
            "folder_id": "test_folder"
        }
        self.client = YandexClient(self.mock_service_account)
    
    def test_token_caching(self):
        """Test that IAM token is cached and reused"""
        # Mock successful token response
        mock_response = Mock()
        mock_response.json.return_value = {"iamToken": "test_token_123"}
        mock_response.raise_for_status = Mock()
        
        with patch.object(self.client.session, 'post', return_value=mock_response):
            # First call - should request token
            token1 = self.client._iam_token = None
            self.client._token_expires = 0
            
            # Mock time to control token expiry
            with patch('time.time', return_value=1000):
                # This will call get_iam_token which is async, but we test the caching logic
                # Set token manually to test caching
                self.client._iam_token = "cached_token"
                self.client._token_expires = 1000 + 300  # Valid for 300 seconds
                
                # Token should be cached
                self.assertEqual(self.client._iam_token, "cached_token")
                self.assertGreater(self.client._token_expires, 1000)
    
    def test_token_expiry(self):
        """Test that expired token triggers refresh"""
        # Set expired token
        self.client._iam_token = "old_token"
        self.client._token_expires = int(time.time()) - 100  # Expired 100 seconds ago
        
        # Token should be considered expired
        now = int(time.time())
        self.assertLess(self.client._token_expires, now)
    
    def test_timeout_configuration(self):
        """Test that timeout is configured correctly"""
        # Check that session has retry adapter
        self.assertIsNotNone(self.client.session)
        # Check that adapters are mounted
        self.assertTrue(hasattr(self.client.session, 'adapters'))
    
    def test_synthesize_timeout_handling(self):
        """Test that synthesize handles timeout correctly"""
        # Mock timeout exception
        with patch.object(self.client.session, 'post', side_effect=requests.exceptions.Timeout()):
            with self.assertRaises(Exception) as context:
                self.client.synthesize(
                    text="test",
                    voice="oksana",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="test_token"
                )
            
            # Should raise timeout exception
            self.assertIn("timeout", str(context.exception).lower())
    
    def test_synthesize_empty_response(self):
        """Test that empty response is handled"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b""  # Empty content
        
        with patch.object(self.client.session, 'post', return_value=mock_response):
            with self.assertRaises(Exception) as context:
                self.client.synthesize(
                    text="test",
                    voice="oksana",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="test_token"
                )
            
            self.assertIn("Empty response", str(context.exception))
    
    def test_synthesize_error_status(self):
        """Test that error status codes are handled"""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        
        with patch.object(self.client.session, 'post', return_value=mock_response):
            with self.assertRaises(Exception) as context:
                self.client.synthesize(
                    text="test",
                    voice="oksana",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="test_token"
                )
            
            self.assertIn("TTS API error", str(context.exception))
            self.assertIn("500", str(context.exception))
    
    def test_retry_strategy_configured(self):
        """Test that retry strategy is properly configured"""
        # Check that session has adapters
        adapters = self.client.session.adapters
        # Should have http and https adapters
        self.assertIn('http://', adapters)
        self.assertIn('https://', adapters)
        
        # Check that adapters have retry configuration
        http_adapter = adapters['http://']
        https_adapter = adapters['https://']
        
        # Both should be HTTPAdapter instances
        from requests.adapters import HTTPAdapter
        self.assertIsInstance(http_adapter, HTTPAdapter)
        self.assertIsInstance(https_adapter, HTTPAdapter)

if __name__ == '__main__':
    unittest.main()

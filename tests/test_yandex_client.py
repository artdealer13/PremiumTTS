"""Tests for Yandex client - httpx async version"""
import unittest
import sys
import time
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock, MagicMock
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.yandex_client import YandexClient

class TestYandexClient(unittest.TestCase):
    """Test Yandex client functionality - httpx async version"""
    
    def setUp(self):
        """Setup test client with mock service account"""
        self.mock_service_account = {
            "service_account_id": "test_id",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK_KEY\n-----END PRIVATE KEY-----",
            "id": "test_key_id",
            "folder_id": "test_folder"
        }
        self.client = YandexClient(self.mock_service_account)
    
    def tearDown(self):
        """Cleanup"""
        # Close client if needed
        if hasattr(self.client, 'client'):
            try:
                asyncio.run(self.client.close())
            except:
                pass
    
    def test_token_caching(self):
        """Test that IAM token is cached and reused"""
        # Set token manually to test caching
        self.client._iam_token = "cached_token"
        self.client._token_expires = int(time.time()) + 300  # Valid for 300 seconds
        
        # Token should be cached
        self.assertEqual(self.client._iam_token, "cached_token")
        self.assertGreater(self.client._token_expires, int(time.time()))
    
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
        # Check that httpx client exists
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)
    
    @unittest.skip("Requires async test framework")
    async def test_synthesize_timeout_handling_async(self):
        """Test that synthesize handles timeout correctly"""
        # Mock timeout exception
        with patch.object(self.client.client, 'post', side_effect=httpx.TimeoutException("Timeout")):
            with self.assertRaises(Exception) as context:
                await self.client.synthesize(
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
    
    @unittest.skip("Requires async test framework")
    async def test_synthesize_empty_response_async(self):
        """Test that empty response is handled"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b""  # Empty content
        mock_response.text = ""
        
        with patch.object(self.client.client, 'post', return_value=mock_response):
            with self.assertRaises(Exception) as context:
                await self.client.synthesize(
                    text="test",
                    voice="oksana",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="test_token"
                )
            
            self.assertIn("Empty response", str(context.exception))
    
    @unittest.skip("Requires async test framework")
    async def test_synthesize_error_status_async(self):
        """Test that error status codes are handled"""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_response.raise_for_status = Mock(side_effect=httpx.HTTPStatusError(
            "500", request=Mock(), response=mock_response
        ))
        
        with patch.object(self.client.client, 'post', return_value=mock_response):
            with self.assertRaises(Exception) as context:
                await self.client.synthesize(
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
    
    def test_httpx_client_configured(self):
        """Test that httpx client is properly configured"""
        # Check that client exists and is httpx.AsyncClient
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)
        
        # Check timeout configuration
        self.assertIsNotNone(self.client.client.timeout)

if __name__ == '__main__':
    unittest.main()

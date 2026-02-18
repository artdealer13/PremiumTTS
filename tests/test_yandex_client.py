"""Tests for Yandex client - httpx async version"""
import unittest
import sys
import time
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.yandex_client import YandexClient
from app.exceptions import (
    YandexAuthError,
    YandexAPIError,
    YandexServerError,
    YandexTimeoutError,
)


class TestYandexClient(unittest.TestCase):
    """Test Yandex client - httpx async"""

    def setUp(self):
        self.mock_sa = {
            "service_account_id": "test_id",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK_KEY\n-----END PRIVATE KEY-----",
            "id": "test_key_id",
            "folder_id": "test_folder",
        }
        self.client = YandexClient(self.mock_sa)

    def tearDown(self):
        if hasattr(self.client, "client"):
            try:
                asyncio.run(self.client.close())
            except Exception:
                pass

    def test_token_caching(self):
        self.client._iam_token = "cached_token"
        self.client._token_expires_monotonic = time.monotonic() + 300
        self.assertEqual(self.client._iam_token, "cached_token")
        self.assertGreater(self.client._token_expires_monotonic, time.monotonic())

    def test_token_expiry(self):
        self.client._iam_token = "old_token"
        self.client._token_expires_monotonic = time.monotonic() - 100
        self.assertLess(self.client._token_expires_monotonic, time.monotonic())

    def test_timeout_configuration(self):
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)

    def test_httpx_client_configured(self):
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)
        self.assertIsNotNone(self.client.client.timeout)

    def test_get_iam_token_timeout_raises_typed_error(self):
        """IAM timeout should raise YandexTimeoutError, not generic Exception."""

        async def run():
            with patch("app.yandex_client.jwt.encode", return_value="mock_jwt"):
                with patch.object(
                    self.client.client,
                    "post",
                    new_callable=AsyncMock,
                    side_effect=httpx.TimeoutException("Timeout"),
                ):
                    with self.assertRaises(YandexTimeoutError):
                        await self.client.get_iam_token()

        asyncio.run(run())

    def test_api_key_header_fallback_to_bearer(self):
        """Invalid YANDEX_API_KEY_HEADER should fallback to Bearer."""

        async def run():
            mr = Mock()
            mr.status_code = 200
            mr.content = b"audio_data"
            mr.text = ""

            with patch.object(self.client.client, "post", new_callable=AsyncMock, return_value=mr) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    with patch.dict(
                        "os.environ",
                        {"YANDEX_API_KEY_HEADER": "Invalid-Header"},
                        clear=False,
                    ):
                        mock_settings.yandex_api_key = "api_key_value"
                        out = await self.client.synthesize(
                            text="test",
                            voice="oksana",
                            language="ru-RU",
                            format="mp3",
                            sample_rate="48000",
                            folder_id="test_folder",
                            iam_token="ignored",
                        )

            self.assertEqual(out, b"audio_data")
            _, kwargs = mock_post.call_args
            self.assertEqual(kwargs["headers"]["Authorization"], "Bearer api_key_value")

        asyncio.run(run())

    def test_synthesize_timeout_handling(self):
        """Sync wrapper: synthesize raises on timeout"""
        async def run():
            with patch.object(
                self.client.client, "post", new_callable=AsyncMock, side_effect=httpx.TimeoutException("Timeout")
            ):
                with self.assertRaises(YandexTimeoutError):
                    await self.client.synthesize(
                        text="test",
                        voice="oksana",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                    )

        asyncio.run(run())

    def test_synthesize_empty_response(self):
        """Sync wrapper: synthesize raises on empty body"""
        async def run():
            mr = Mock()
            mr.status_code = 200
            mr.content = b""
            mr.text = ""
            with patch.object(self.client.client, "post", new_callable=AsyncMock, return_value=mr):
                with self.assertRaises(YandexAPIError) as ctx:
                    await self.client.synthesize(
                        text="test",
                        voice="oksana",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                    )
                self.assertIn("Empty response", str(ctx.exception))

        asyncio.run(run())

    def test_synthesize_error_status(self):
        """Sync wrapper: synthesize raises on 5xx"""
        async def run():
            mr = Mock()
            mr.status_code = 500
            mr.text = "Internal Server Error"
            with patch.object(self.client.client, "post", new_callable=AsyncMock, return_value=mr):
                with self.assertRaises(YandexServerError) as ctx:
                    await self.client.synthesize(
                        text="test",
                        voice="oksana",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                    )
                # YandexServerError should include status code
                self.assertIsInstance(ctx.exception, YandexServerError)

        asyncio.run(run())

    def test_synthesize_ok_returns_bytes(self):
        """Sync wrapper: synthesize returns bytes on success"""
        async def run():
            mr = Mock()
            mr.status_code = 200
            mr.content = b"\xff\xfb\x90\x00" + b"\x00" * 100
            mr.text = ""
            with patch.object(self.client.client, "post", new_callable=AsyncMock, return_value=mr):
                out = await self.client.synthesize(
                    text="test",
                    voice="oksana",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                )
            self.assertIsInstance(out, bytes)
            self.assertGreater(len(out), 0)

        asyncio.run(run())
    
    def test_retry_on_timeout(self):
        """Retry should work on timeout errors"""
        async def run():
            client = YandexClient(self.mock_sa)
            
            # Mock httpx.AsyncClient.post to fail twice with timeout, then succeed
            call_count = 0
            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                if call_count <= 2:
                    raise httpx.TimeoutException("Simulated timeout")
                # Third attempt succeeds
                mock_response = Mock()
                mock_response.status_code = 200
                mock_response.content = b"audio_data"
                return mock_response
            
            with patch.object(client.client, 'post', new=mock_post):
                result = await client.synthesize_with_retry(
                    text="test",
                    voice="alena",
                    language="ru-RU",
                    format="lpcm",
                    sample_rate="48000",
                    folder_id="test_folder",
                    iam_token="test_token",
                    max_retries=3
                )
                
                self.assertEqual(call_count, 3)  # 2 failures + 1 success
                self.assertEqual(result, b"audio_data")
        
        asyncio.run(run())
    
    def test_retry_on_server_error(self):
        """Retry should work on 5xx server errors"""
        async def run():
            client = YandexClient(self.mock_sa)
            
            call_count = 0
            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    mock_response = Mock()
                    mock_response.status_code = 503  # Service unavailable
                    mock_response.text = "Service temporarily unavailable"
                    return mock_response
                # Second attempt succeeds
                mock_response = Mock()
                mock_response.status_code = 200
                mock_response.content = b"audio_data"
                return mock_response
            
            with patch.object(client.client, 'post', new=mock_post):
                result = await client.synthesize_with_retry(
                    text="test",
                    voice="alena",
                    language="ru-RU",
                    format="lpcm",
                    sample_rate="48000",
                    folder_id="test_folder",
                    iam_token="test_token",
                    max_retries=3
                )
                
                self.assertEqual(call_count, 2)  # 1 failure + 1 success
                self.assertEqual(result, b"audio_data")
        
        asyncio.run(run())
    
    def test_no_retry_on_auth_error(self):
        """Should NOT retry on authentication errors (permanent)"""
        async def run():
            client = YandexClient(self.mock_sa)
            
            call_count = 0
            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                mock_response = Mock()
                mock_response.status_code = 401  # Auth error
                mock_response.text = "Unauthorized"
                return mock_response
            
            with patch.object(client.client, 'post', new=mock_post):
                with self.assertRaises(YandexAuthError):
                    await client.synthesize_with_retry(
                        text="test",
                        voice="alena",
                        language="ru-RU",
                        format="lpcm",
                        sample_rate="48000",
                        folder_id="test_folder",
                        iam_token="test_token",
                        max_retries=3
                    )
                
                # Should fail immediately, no retries
                self.assertEqual(call_count, 1)
        
        asyncio.run(run())
    
    def test_retry_exhausted(self):
        """Should raise after max retries exhausted"""
        async def run():
            client = YandexClient(self.mock_sa)
            
            call_count = 0
            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                # Always timeout
                raise httpx.TimeoutException("Persistent timeout")
            
            with patch.object(client.client, 'post', new=mock_post):
                with self.assertRaises(YandexTimeoutError):
                    await client.synthesize_with_retry(
                        text="test",
                        voice="alena",
                        language="ru-RU",
                        format="lpcm",
                        sample_rate="48000",
                        folder_id="test_folder",
                        iam_token="test_token",
                        max_retries=3
                    )
                
                # Should try 3 times
                self.assertEqual(call_count, 3)
        
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()

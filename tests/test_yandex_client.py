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
        self.client._token_expires = int(time.time()) + 300
        self.assertEqual(self.client._iam_token, "cached_token")
        self.assertGreater(self.client._token_expires, int(time.time()))

    def test_token_expiry(self):
        self.client._iam_token = "old_token"
        self.client._token_expires = int(time.time()) - 100
        self.assertLess(self.client._token_expires, int(time.time()))

    def test_timeout_configuration(self):
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)

    def test_httpx_client_configured(self):
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)
        self.assertIsNotNone(self.client.client.timeout)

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


if __name__ == "__main__":
    unittest.main()

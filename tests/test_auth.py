"""API key auth middleware tests."""

import asyncio
import os
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

os.environ["PREMIUM_TTS_API_KEY"] = "test-api-key"


FAKE_SA = {
    "service_account_id": "test_sa",
    "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK\n-----END PRIVATE KEY-----",
    "id": "key_id",
    "folder_id": "test_folder",
}


@pytest.fixture(autouse=True)
def isolate_from_filesystem(tmp_path):
    """Isolate tests from real filesystem paths and local DB state."""
    with patch.dict(
        os.environ,
        {
            "AUDIO_FILES_DIR": str(tmp_path / "audio"),
            "DATABASE_PATH": str(tmp_path / "test.db"),
        },
    ):
        (tmp_path / "audio").mkdir(parents=True, exist_ok=True)
        yield


def _mock_yandex_client():
    client = MagicMock()
    client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    client.synthesize = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 200)
    client.synthesize_with_retry = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 200)
    client.close = AsyncMock(return_value=None)
    return client


@patch("app.tts_service.Config._load_service_account", return_value=FAKE_SA)
@patch("app.yandex_client.YandexClient", side_effect=lambda cfg: _mock_yandex_client())
def _get_app(*args, **kwargs):
    from app.tts_service import app

    return app


def _client():
    import httpx

    app = _get_app()
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    )


def _run(coro):
    return asyncio.run(coro)


@contextmanager
def _temp_env(name, value):
    had_original = name in os.environ
    original = os.environ.get(name)
    try:
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
        yield
    finally:
        if had_original:
            os.environ[name] = original
        else:
            os.environ.pop(name, None)


class TestAPIKeyAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = _client()

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "client") and cls.client:
            _run(cls.client.aclose())

    def test_request_without_key_returns_401(self):
        async def _test():
            response = await self.client.get("/voices")
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json(), {"detail": "Invalid or missing API key"})
            correlation_id = response.headers.get("X-Correlation-ID")
            self.assertTrue(correlation_id)

        _run(_test())

    def test_request_with_invalid_key_returns_401(self):
        async def _test():
            response = await self.client.get("/voices", headers={"X-API-Key": "wrong-key"})
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json(), {"detail": "Invalid or missing API key"})

        _run(_test())

    def test_request_with_valid_key_returns_200(self):
        async def _test():
            response = await self.client.get("/voices", headers={"X-API-Key": "test-api-key"})
            self.assertEqual(response.status_code, 200)

        _run(_test())

    def test_public_health_without_key_returns_200(self):
        async def _test():
            response = await self.client.get("/health")
            self.assertEqual(response.status_code, 200)

        _run(_test())

    def test_static_css_without_key_returns_200(self):
        async def _test():
            response = await self.client.get("/static/css/premium-main.css")
            self.assertEqual(response.status_code, 200)

        _run(_test())

    def test_request_without_key_allowed_when_auth_not_configured(self):
        async def _test():
            with _temp_env("PREMIUM_TTS_API_KEY", None):
                response = await self.client.get("/voices")
            self.assertEqual(response.status_code, 200)

        _run(_test())


if __name__ == "__main__":
    unittest.main()

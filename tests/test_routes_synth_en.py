import importlib
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import pytest_asyncio

sys.path.insert(0, str(Path(__file__).parent.parent))


pytestmark = pytest.mark.asyncio

API_KEY = "test-api-key"
AUDIO_BYTES = b"\xff\xfb\x90\x00" + b"\x00" * 512


def _build_upstream_client() -> MagicMock:
    client = MagicMock()
    client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    client.synthesize = AsyncMock(return_value=AUDIO_BYTES)
    client.synthesize_with_retry = AsyncMock(return_value=AUDIO_BYTES)
    client.close = AsyncMock(return_value=None)
    return client


@pytest.fixture(scope="module")
def tts_app_module_en():
    upstream_client = _build_upstream_client()
    sber_client = _build_upstream_client()

    with patch.dict(
        os.environ,
        {
            "PREMIUM_TTS_API_KEY": API_KEY,
            "YANDEX_API_KEY": "fake-yandex-key",
        },
        clear=False,
    ), patch(
        "app.yandex_client.YandexClient", side_effect=lambda cfg: upstream_client
    ), patch(
        "app.sber_client.SberClient", side_effect=lambda: sber_client
    ):
        sys.modules.pop("app.tts_service", None)
        tts_service = importlib.import_module("app.tts_service")
        tts_service.app.state.limiter.enabled = False
        yield tts_service


@pytest_asyncio.fixture
async def client(tts_app_module_en):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=tts_app_module_en.app),
        base_url="http://test",
        headers={"X-API-Key": API_KEY},
    ) as async_client:
        yield async_client


async def test_synthesize_premium_en_only_smoke_returns_audio_200(client):
    response = await client.post(
        "/synthesize_premium",
        data={
            "text": "Hello world",
            "voice": "john",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "en-US",
        },
    )

    assert response.status_code == 200, response.text[:500] if response.text else ""
    assert "audio" in (response.headers.get("content-type") or "").lower()
    assert response.headers.get("x-output-type") == "combined"
    assert len(response.content) > 0

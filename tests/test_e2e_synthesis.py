"""E2E smoke tests for /synthesize_v2 without real provider calls."""

import importlib
import os
import sys
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import pytest_asyncio

sys.path.insert(0, str(Path(__file__).parent.parent))

pytestmark = pytest.mark.asyncio

API_KEY = "test-api-key"
FAKE_AUDIO = b"\xff\xfb\x90\x00" + b"\x00" * 256


def _build_upstream_client(fake_audio: bytes) -> MagicMock:
    client = MagicMock()
    client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    client.synthesize = AsyncMock(return_value=fake_audio)
    client.synthesize_with_retry = AsyncMock(return_value=fake_audio)
    client.close = AsyncMock(return_value=None)
    return client


def _unique_text(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


@pytest.fixture(scope="module")
def tts_app_module():
    upstream_client = _build_upstream_client(FAKE_AUDIO)
    sber_client = _build_upstream_client(FAKE_AUDIO)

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
        yield tts_service, upstream_client


@pytest.fixture(autouse=True)
def reset_upstream_client(tts_app_module):
    _, upstream_client = tts_app_module
    upstream_client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    upstream_client.synthesize = AsyncMock(return_value=FAKE_AUDIO)
    upstream_client.synthesize_with_retry = AsyncMock(return_value=FAKE_AUDIO)
    upstream_client.close = AsyncMock(return_value=None)


@pytest_asyncio.fixture
async def client(tts_app_module):
    tts_service, _ = tts_app_module
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=tts_service.app),
        base_url="http://test",
        headers={"X-API-Key": API_KEY},
    ) as async_client:
        yield async_client


async def test_synthesize_v2_returns_audio_url(client):
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("e2e-url"),
            "voice": "oksana",
            "language": "ru-RU",
            "format": "mp3",
            "sampleRate": "48000",
        },
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    audio_url = payload.get("audio_url") or payload.get("file_url")
    assert audio_url, f"No audio URL in payload: {payload}"
    assert audio_url.endswith(".mp3")


async def test_synthesize_v2_alignment_map_present(client):
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": "Привет мир",
            "voice": "oksana",
            "language": "ru-RU",
            "format": "mp3",
            "sampleRate": "48000",
        },
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    alignment_map = payload.get("alignment_map")
    assert isinstance(alignment_map, list)
    assert len(alignment_map) > 0, f"alignment_map is empty: {payload}"

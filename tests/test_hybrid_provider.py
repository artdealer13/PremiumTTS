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

AUDIO_BYTES = b"\xff\xfb\x90\x00" + b"\x00" * 512
API_KEY = "test-api-key"


@pytest.fixture
def hybrid_app_module():
    upstream_yandex = MagicMock()
    upstream_yandex.get_iam_token = AsyncMock(return_value="fake_yandex_token")
    upstream_yandex.synthesize = AsyncMock(return_value=AUDIO_BYTES)
    upstream_yandex.synthesize_with_retry = AsyncMock(return_value=AUDIO_BYTES)
    upstream_yandex.close = AsyncMock(return_value=None)

    upstream_sber = MagicMock()
    upstream_sber.get_iam_token = AsyncMock(return_value="fake_sber_token")
    upstream_sber.synthesize = AsyncMock(return_value=AUDIO_BYTES)
    upstream_sber.synthesize_with_retry = AsyncMock(return_value=AUDIO_BYTES)
    upstream_sber.close = AsyncMock(return_value=None)

    with (
        patch.object(
            importlib.import_module("app.settings").settings,
            "tts_provider",
            "hybrid",
            create=True,
        ),
        patch.object(
            importlib.import_module("app.settings").settings,
            "hybrid_mode",
            True,
            create=True,
        ),
        patch.object(
            importlib.import_module("app.settings").settings,
            "yandex_api_key",
            "fake-yandex-key",
            create=True,
        ),
        patch.object(
            importlib.import_module("app.settings").settings,
            "sber_client_id",
            "sber-client-id",
            create=True,
        ),
        patch.object(
            importlib.import_module("app.settings").settings,
            "sber_client_secret",
            "sber-client-secret",
            create=True,
        ),
        patch.dict(
            os.environ,
            {
                "PREMIUM_TTS_API_KEY": API_KEY,
            },
            clear=False,
        ),
        patch("app.yandex_client.YandexClient", side_effect=lambda cfg: upstream_yandex),
        patch("app.sber_client.SberClient", side_effect=lambda: upstream_sber),
    ):
        sys.modules.pop("app.tts_service", None)
        tts_service = importlib.import_module("app.tts_service")
        tts_service.service.tts_provider_name = "hybrid"
        tts_service.service.hybrid_mode = True
        tts_service.app.state.limiter.enabled = False
        yield tts_service, upstream_yandex, upstream_sber


@pytest_asyncio.fixture
async def client(hybrid_app_module):
    tts_service, _, _ = hybrid_app_module
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=tts_service.app),
        base_url="http://test",
        headers={"X-API-Key": API_KEY},
    ) as async_client:
        yield async_client


@pytest.mark.asyncio
async def test_hybrid_mode_uses_sber_for_long_emotional_text(client, hybrid_app_module):
    _tts_service, upstream_yandex, upstream_sber = hybrid_app_module
    unique_tail = uuid.uuid4().hex
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": (
                "Это невероятно важно! "
                + ("Очень эмоциональный и длинный текст с живой интонацией. " * 20)
                + unique_tail
            ),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
            "emotion": "good",
        },
    )

    assert response.status_code == 200, response.text[:500] if response.text else ""
    payload = response.json()
    assert payload["provider_used"] == "sber"
    assert payload["degradation_reason"] == ""
    assert upstream_sber.synthesize_with_retry.await_count >= 1
    assert upstream_yandex.synthesize_with_retry.await_count == 0


@pytest.mark.asyncio
async def test_hybrid_mode_uses_yandex_for_short_technical_text(client, hybrid_app_module):
    _tts_service, upstream_yandex, upstream_sber = hybrid_app_module
    unique_tail = uuid.uuid4().hex
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": f"API v2 returns JSON payloads fast. {unique_tail}",
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
        },
    )

    assert response.status_code == 200, response.text[:500] if response.text else ""
    payload = response.json()
    assert payload["provider_used"] == "yandex"
    assert payload["degradation_reason"] == ""
    assert upstream_yandex.synthesize_with_retry.await_count >= 1
    assert upstream_sber.synthesize_with_retry.await_count == 0


@pytest.mark.asyncio
async def test_hybrid_provider_forced_yandex_when_hybrid_mode_disabled(client, hybrid_app_module):
    tts_service, upstream_yandex, upstream_sber = hybrid_app_module
    tts_service.service.tts_provider_name = "hybrid"
    tts_service.service.hybrid_mode = False

    unique_tail = uuid.uuid4().hex
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": (
                "Это невероятно важно! "
                + ("Эмоциональный и длинный текст для forced Yandex проверки. " * 20)
                + unique_tail
            ),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
            "emotion": "good",
        },
    )

    assert response.status_code == 200, response.text[:500] if response.text else ""
    payload = response.json()
    assert payload["provider_used"] == "yandex"
    assert upstream_yandex.synthesize_with_retry.await_count >= 1
    assert upstream_sber.synthesize_with_retry.await_count == 0

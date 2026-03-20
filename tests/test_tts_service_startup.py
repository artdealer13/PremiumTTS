"""Startup logging order tests for tts_service."""

import importlib
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

os.environ.setdefault("PREMIUM_TTS_API_KEY", "test-api-key")

FAKE_SA = {
    "service_account_id": "test_sa",
    "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK\n-----END PRIVATE KEY-----",
    "id": "key_id",
    "folder_id": "test_folder",
}


def _mock_yandex_client():
    client = MagicMock()
    client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    client.synthesize = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 200)
    client.synthesize_with_retry = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 200)
    client.close = AsyncMock(return_value=None)
    return client


@patch("app.config.Config._load_service_account", return_value=FAKE_SA)
@patch("app.yandex_client.YandexClient", side_effect=lambda cfg: _mock_yandex_client())
def _get_tts_module(*_args, **_kwargs):
    sys.modules.pop("app.tts_service", None)
    return importlib.import_module("app.tts_service")


@pytest.mark.asyncio
async def test_startup_event_configures_logging_before_banner(monkeypatch):
    tts_service = _get_tts_module()

    startup_handlers = [h for h in tts_service.app.router.on_startup if h.__name__ == "startup_event"]
    assert len(startup_handlers) == 1

    calls = []

    def fake_setup_loguru():
        calls.append("setup_loguru")

    def fake_banner():
        calls.append("startup_banner")

    monkeypatch.setattr(tts_service.service.config, "_setup_loguru", fake_setup_loguru)
    monkeypatch.setattr(tts_service.service, "_log_startup_banner", fake_banner)

    await startup_handlers[0]()

    assert calls == ["setup_loguru", "startup_banner"]

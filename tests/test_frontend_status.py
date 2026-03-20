"""Frontend status/reset endpoint tests."""

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import pytest_asyncio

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
def _get_app(*args, **kwargs):
    from app.tts_service import app

    return app


@pytest_asyncio.fixture
async def client():
    app = _get_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"X-API-Key": "test-api-key"},
    ) as c:
        yield c


@pytest.mark.asyncio
async def test_frontend_reset_clears_status_and_sets_updated_at(client):
    reset_resp = await client.post("/api/frontend/reset")
    assert reset_resp.status_code == 200

    status_resp = await client.get("/api/frontend/status")
    assert status_resp.status_code == 200

    data = status_resp.json()
    frontend = data.get("frontend", {})

    assert frontend.get("broken") is False
    assert frontend.get("fatal_count") == 0
    assert frontend.get("error_count") == 0
    assert frontend.get("updated_at") is not None


@pytest.mark.asyncio
async def test_frontend_status_get_is_idempotent_after_reset(client):
    reset_resp = await client.post("/api/frontend/reset")
    assert reset_resp.status_code == 200

    first = await client.get("/api/frontend/status")
    second = await client.get("/api/frontend/status")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()


@pytest.mark.asyncio
async def test_frontend_reset_updates_timestamp_each_time(client):
    first_reset = await client.post("/api/frontend/reset")
    assert first_reset.status_code == 200

    first_status = await client.get("/api/frontend/status")
    first_updated_at = first_status.json().get("frontend", {}).get("updated_at")
    assert first_updated_at is not None

    await asyncio.sleep(0.01)

    second_reset = await client.post("/api/frontend/reset")
    assert second_reset.status_code == 200

    second_status = await client.get("/api/frontend/status")
    second_updated_at = second_status.json().get("frontend", {}).get("updated_at")
    assert second_updated_at is not None

    assert second_updated_at != first_updated_at


@pytest.mark.asyncio
async def test_frontend_manual_fatal_does_not_set_broken(client):
    await client.post("/api/frontend/reset")

    log_resp = await client.post(
        "/api/frontend/log",
        json={
            "source": "manual",
            "severity": "fatal",
            "event": "manual_fatal",
            "message": "manual fatal should not break frontend",
        },
    )
    assert log_resp.status_code == 200

    status_resp = await client.get("/api/frontend/status")
    frontend = status_resp.json().get("frontend", {})
    assert frontend.get("broken") is False


@pytest.mark.asyncio
async def test_frontend_browser_fatal_sets_broken_true(client):
    await client.post("/api/frontend/reset")

    log_resp = await client.post(
        "/api/frontend/log",
        json={
            "source": "browser",
            "severity": "fatal",
            "event": "browser_fatal",
            "message": "browser fatal should break frontend",
        },
    )
    assert log_resp.status_code == 200

    status_resp = await client.get("/api/frontend/status")
    frontend = status_resp.json().get("frontend", {})
    assert frontend.get("broken") is True


@pytest.mark.asyncio
async def test_frontend_missing_source_defaults_to_browser_behavior(client):
    await client.post("/api/frontend/reset")

    log_resp = await client.post(
        "/api/frontend/log",
        json={
            "severity": "fatal",
            "event": "missing_source_fatal",
            "message": "missing source should behave as browser",
        },
    )
    assert log_resp.status_code == 200

    status_resp = await client.get("/api/frontend/status")
    frontend = status_resp.json().get("frontend", {})
    assert frontend.get("broken") is True


@pytest.mark.asyncio
async def test_frontend_browser_error_non_fatal_keeps_broken_false(client):
    await client.post("/api/frontend/reset")

    log_resp = await client.post(
        "/api/frontend/log",
        json={
            "source": "browser",
            "severity": "error",
            "event": "browser_error",
            "message": "browser error should not set broken flag",
        },
    )
    assert log_resp.status_code == 200

    status_resp = await client.get("/api/frontend/status")
    frontend = status_resp.json().get("frontend", {})
    assert frontend.get("broken") is False

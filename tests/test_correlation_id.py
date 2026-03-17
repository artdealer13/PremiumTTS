"""Correlation ID middleware tests."""

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import pytest_asyncio
from asgi_correlation_id import correlation_id
from loguru import logger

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

    if not any(route.path == "/__cid_test" for route in app.routes):
        @app.get("/__cid_test")
        async def _cid_test_route():
            logger.info("CID_TEST")
            return {"request_id": correlation_id.get()}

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


@pytest_asyncio.fixture
async def client_without_key():
    app = _get_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        yield c


@pytest.mark.asyncio
async def test_parallel_requests_have_distinct_request_ids_in_logs(client):
    captured_logs = []
    sink_id = logger.add(captured_logs.append, format="{extra[request_id]}|{message}", level="INFO")

    try:
        responses = await asyncio.gather(
            client.get("/__cid_test"),
            client.get("/__cid_test"),
        )
    finally:
        logger.remove(sink_id)

    for response in responses:
        assert response.status_code == 200

    response_ids = {resp.json()["request_id"] for resp in responses}
    assert len(response_ids) == 2
    assert all(response_ids)

    cid_logs = [line for line in captured_logs if line.endswith("|CID_TEST\n")]
    assert len(cid_logs) >= 2

    log_request_ids = {line.split("|", 1)[0] for line in cid_logs}
    assert len(log_request_ids) >= 2
    assert "no-id" not in log_request_ids


@pytest.mark.asyncio
async def test_unauthorized_response_includes_correlation_id_header(client_without_key):
    response = await client_without_key.get("/voices")

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}
    correlation_header = response.headers.get("X-Correlation-ID")
    assert correlation_header

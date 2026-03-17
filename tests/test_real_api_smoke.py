"""Real Yandex API smoke test (manual, opt-in).

This test is intentionally skipped by default to keep CI/local quick checks stable.
Run only when you want to validate real credentials and provider availability.
"""

import os

import pytest

from app.settings import settings
from app.yandex_client import YandexClient


pytestmark = pytest.mark.integration


_RUN_REAL = os.getenv("RUN_REAL_API_TESTS") == "1"
_API_KEY = os.getenv("YANDEX_API_KEY") or settings.yandex_api_key
_FOLDER_ID = os.getenv("YANDEX_FOLDER_ID") or settings.yandex_folder_id
_HAS_API_KEY_MODE = bool(_API_KEY and _FOLDER_ID)


@pytest.mark.skipif(not _RUN_REAL, reason="Set RUN_REAL_API_TESTS=1 to enable real API smoke tests")
@pytest.mark.skipif(
    not _HAS_API_KEY_MODE,
    reason="Requires YANDEX_API_KEY and YANDEX_FOLDER_ID in environment/.env",
)
@pytest.mark.asyncio
async def test_real_yandex_api_smoke_synthesize_mp3() -> None:
    """Minimal real-call smoke: synthesize short RU text and verify non-empty audio bytes."""
    client = YandexClient(service_account={})

    try:
        audio = await client.synthesize(
            text="Проверка живого API.",
            voice="oksana",
            language="ru-RU",
            format="mp3",
            sample_rate="48000",
            folder_id=_FOLDER_ID,
            iam_token="",  # API key mode does not require IAM token
            speed="1.0",
            emotion="neutral",
        )
    finally:
        await client.close()

    assert isinstance(audio, (bytes, bytearray))
    # Small threshold just to confirm we received actual audio payload.
    assert len(audio) > 128

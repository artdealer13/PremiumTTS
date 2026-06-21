from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.config import settings
from app.yandex_client import TTS_URL, validate_config


async def _check() -> int:
    if not settings.yandex_api_key or not settings.yandex_folder_id:
        print("NOT READY: задайте YANDEX_API_KEY и YANDEX_FOLDER_ID в .env")
        return 1

    try:
        validate_config()
    except ValueError as exc:
        print(f"NOT READY: {exc}")
        return 1

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(TTS_URL)
    except httpx.TimeoutException:
        print("NOT READY: таймаут подключения к tts.api.cloud.yandex.net")
        return 1
    except httpx.NetworkError as exc:
        print(f"NOT READY: сеть недоступна ({exc})")
        return 1

    if resp.status_code == 405:
        print("READY: ключи заданы, SpeechKit доступен (GET -> 405 — нормально, нужен POST)")
        return 0

    print(f"WARN: SpeechKit ответил {resp.status_code}, ожидали 405 на GET")
    return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_check()))

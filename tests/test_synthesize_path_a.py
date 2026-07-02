import os
import sys
import pathlib
import pytest
from fastapi.testclient import TestClient

# Ensure the project root is on sys.path for pytest invocation
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.main import app
from app.config import settings

client = TestClient(app)


@pytest.mark.skipif(not settings.yandex_api_key or not settings.yandex_folder_id, reason="No Yandex credentials in env")
def test_synthesize_returns_200_and_audio():
    long_text = "Это тестовый большой текст. " * 60
    resp = client.post("/synthesize", data={"text": long_text, "voice": "lera"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("audio/mpeg")
    assert len(resp.content) > 0

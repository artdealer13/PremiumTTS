import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.main import _chunk_text, _safe_audio_file_path, app
from app.yandex_client import (
    _build_payload,
    _http_error_message,
    collect_audio_from_ndjson,
)
import base64
import json

client = TestClient(app)


def test_chunk_text_basic():
    text = "Привет. Это тестовое предложение. А вот ещё одно длинное предложение, которое должно быть разбито на несколько частей для проверки чанкинга."
    chunks = _chunk_text(text, limit=50)
    assert isinstance(chunks, list)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c) <= 50


def test_chunk_text_empty():
    assert _chunk_text("", limit=50) == []


def test_build_payload_uses_mp3():
    payload = _build_payload("тест", "alexander", "good", 1.0)
    assert payload["outputAudioSpec"]["containerAudio"]["containerAudioType"] == "MP3"
    assert payload["hints"][0] == {"voice": "alexander"}
    assert payload["hints"][1] == {"role": "good"}


def test_build_payload_falls_back_to_neutral():
    payload = _build_payload("тест", "lera", "evil", 1.0)
    assert payload["hints"][1] == {"role": "neutral"}


def test_collect_audio_from_ndjson_decodes_chunks():
    payload = {"result": {"audioChunk": {"data": base64.b64encode(b"ID3test").decode()}}}
    audio = collect_audio_from_ndjson(json.dumps(payload))

    assert audio == b"ID3test"


def test_http_error_message_includes_hint():
    message = _http_error_message(401, '{"error":"unauthorized"}')
    assert "401" in message
    assert "YANDEX_API_KEY" in message


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "api_key_set" in data
    assert "folder_id_set" in data


def test_synthesize_rejects_text_over_2000_chars():
    resp = client.post("/synthesize", data={"text": "а" * 2001})
    assert resp.status_code == 400


def test_cache_returns_file_on_second_request(tmp_path, monkeypatch):
    """Второй запрос с тем же текстом должен вернуть кэшированный файл, не вызывая API."""
    import hashlib
    from app.main import AUDIO_DIR

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("speechkit_synthesize should not be called for cache hit")

    text, voice, role, speed = "тест кэша", "lera", "neutral", 1.0
    key = hashlib.md5(f"{text}{voice}{role}{speed:.2f}".encode()).hexdigest()[:16]
    cached = AUDIO_DIR / f"{key}.mp3"

    # Кладём фейковый MP3 в кэш
    cached.write_bytes(b"ID3FAKEAUDIO")
    monkeypatch.setattr(main, "speechkit_synthesize", fail_if_called)

    resp = client.post("/synthesize", data={"text": text, "voice": voice, "role": role, "speed": str(speed)})
    assert resp.status_code == 200
    assert resp.content == b"ID3FAKEAUDIO"

    # Убираем за собой
    cached.unlink(missing_ok=True)


def test_cache_key_includes_speed(monkeypatch, tmp_path):
    """Одинаковый текст с разной скоростью не должен попадать в один и тот же кэш."""
    calls = []

    async def fake_speechkit(*args, **kwargs):
        calls.append(kwargs["speed"])
        return b"ID3fakempegdata"

    monkeypatch.setattr(main, "speechkit_synthesize", fake_speechkit)
    monkeypatch.setattr(main, "_concat_mp3_parts", lambda parts: b"ID3mergedaudio")
    monkeypatch.setattr(main, "save_record", lambda *args, **kwargs: 1)
    monkeypatch.setattr(main, "AUDIO_DIR", tmp_path)

    resp1 = client.post("/synthesize", data={"text": "тест кэша скорости", "voice": "lera", "speed": "1.0"})
    resp2 = client.post("/synthesize", data={"text": "тест кэша скорости", "voice": "lera", "speed": "1.3"})

    assert resp1.status_code == 200
    assert resp2.status_code == 200
    assert calls == [1.0, 1.3]


def test_chunk_text_whitespace_only():
    """Пустой текст с пробелами должен вернуть пустой список."""
    assert _chunk_text("   \n   ", limit=50) == []


def test_chunk_text_respects_limit():
    """Каждый чанк должен быть ≤ limit."""
    long_text = "а" * 500
    chunks = _chunk_text(long_text, limit=100)
    for chunk in chunks:
        assert len(chunk) <= 100, f"Chunk exceeds limit: {len(chunk)} > 100"


def test_synthesize_rejects_whitespace_only():
    """POST с пробелами должно быть отклонено."""
    resp = client.post("/synthesize", data={"text": "   \n   "})
    assert resp.status_code == 400 or "empty" in resp.text.lower()


def test_collect_audio_handles_empty_ndjson():
    assert collect_audio_from_ndjson("") == b""
    assert collect_audio_from_ndjson("\n\n") == b""


def test_synthesize_rejects_unsupported_voice():
    resp = client.post("/synthesize", data={"text": "тест", "voice": "marina"})
    assert resp.status_code == 400
    assert "unsupported voice" in resp.text.lower()


def test_synthesize_rejects_unsupported_role_for_voice():
    resp = client.post("/synthesize", data={"text": "тест", "voice": "lera", "role": "good"})
    assert resp.status_code == 400
    assert "unsupported role" in resp.text.lower()


def test_synthesize_rejects_role_without_voice():
    resp = client.post("/synthesize", data={"text": "тест", "role": "friendly"})
    assert resp.status_code == 400
    assert "role requires explicit voice" in resp.text.lower()


def test_safe_audio_file_path_uses_basename_only():
    p = _safe_audio_file_path("../../etc/passwd.mp3")
    assert p.name == "passwd.mp3"


def test_history_page_renders_full_page(monkeypatch):
    monkeypatch.setattr(main, "get_history", lambda limit=200, sort_by="new": [
        {
            "id": 1,
            "ts": "2026-05-11T10:00:00+00:00",
            "text_preview": "Пример текста",
            "voice": "lera",
            "role": "neutral",
            "file_path": "example.mp3",
            "is_favorite": 0,
        }
    ])

    resp = client.get("/history")
    assert resp.status_code == 200
    assert "История аудио" in resp.text
    assert "Пример текста" in resp.text
    assert "/static/audio/example.mp3" in resp.text


def test_synthesize_concatenates_mp3_bytes_without_decoding(monkeypatch, tmp_path):
    """API возвращает MP3-байты, и backend склеивает их без повторного декодирования."""
    async def fake_speechkit(*args, **kwargs):
        return b"ID3fakempegdata"

    def fake_concat_mp3_parts(parts):
        assert parts and all(part.startswith(b"ID3") for part in parts)
        return b"ID3mergedaudio"

    monkeypatch.setattr(main, "speechkit_synthesize", fake_speechkit)
    monkeypatch.setattr(main, "_concat_mp3_parts", fake_concat_mp3_parts)
    monkeypatch.setattr(main, "save_record", lambda *args, **kwargs: 1)
    monkeypatch.setattr(main, "AUDIO_DIR", tmp_path)

    resp = client.post("/synthesize", data={"text": "а" * 400, "voice": "lera"})

    assert resp.status_code == 200
    assert resp.content == b"ID3mergedaudio"

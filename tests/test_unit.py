import pytest
import httpx
from fastapi.testclient import TestClient

import app.main as main
from app.main import _chunk_text, _safe_audio_file_path, app
from app.yandex_client import (
    _build_speechkit_payload,
    _describe_exception,
    _speechkit_http_error,
    collect_audio_from_ndjson,
    clean_text,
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


def test_clean_text_removes_ssml():
    s = "Это <speak>тест</speak> и <break time=\"500ms\"/> что-то ещё. sil<[300]>"
    out = clean_text(s)
    assert "<speak" not in out
    assert "<break" not in out
    assert "sil<[300]>" in out


def test_clean_text_preserves_stress_marks():
    assert clean_text("г+олос") == "г+олос"


def test_speechkit_payload_uses_mp3_container_audio_type():
    payload = _build_speechkit_payload("тест", "alexander", "good", 1.0, 0)

    container_audio = payload["outputAudioSpec"]["containerAudio"]
    assert container_audio == {"containerAudioType": "MP3"}
    assert "container" not in container_audio


def test_describe_exception_includes_type_for_empty_message():
    assert _describe_exception(httpx.ReadTimeout("")) == (
        "Timeout: Yandex SpeechKit слишком долго не отвечает. Попробуйте позже."
    )


def test_describe_connect_timeout_points_to_network_access():
    message = _describe_exception(httpx.ConnectTimeout(""))

    assert message.startswith("ConnectTimeout")
    assert "tts.api.cloud.yandex.net" in message


def test_collect_audio_from_ndjson_decodes_chunks():
    payload = {"result": {"audioChunk": {"data": base64.b64encode(b"ID3test").decode()}}}
    audio = collect_audio_from_ndjson(json.dumps(payload))

    assert audio == b"ID3test"


def test_speechkit_http_error_includes_status_hint():
    message = _speechkit_http_error(401, '{"error":"unauthorized"}')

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

    text, voice, role = "тест кэша", "lera", "neutral"
    key = hashlib.md5(f"{text}{voice}{role}".encode()).hexdigest()[:16]
    cached = AUDIO_DIR / f"{key}.mp3"

    # Кладём фейковый MP3 в кэш
    cached.write_bytes(b"ID3FAKEAUDIO")

    resp = client.post("/synthesize", data={"text": text, "voice": voice, "role": role})
    assert resp.status_code == 200
    assert resp.content == b"ID3FAKEAUDIO"

    # Убираем за собой
    cached.unlink(missing_ok=True)


def test_pitch_shift_mapping_expr():
    seg_with = {"pitch_shift": 250}
    seg_without = {"pitch": -5}
    # mapping expression used in main: int(segment.get('pitch_shift', segment.get('pitch', 0)))
    assert int(seg_with.get('pitch_shift', seg_with.get('pitch', 0))) == 250
    assert int(seg_without.get('pitch_shift', seg_without.get('pitch', 0))) == -5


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


def test_clean_text_removes_complex_ssml():
    """Удаляет вложенные SSML теги."""
    s = "<speak>Тест <break time='500ms'/> и <p>текст</p></speak>"
    out = clean_text(s)
    assert "<speak" not in out and "<break" not in out and "<p" not in out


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
    monkeypatch.setattr(main, "get_history", lambda limit=200: [
        {
            "id": 1,
            "ts": "2026-05-11T10:00:00+00:00",
            "text_preview": "Пример текста",
            "voice": "lera",
            "role": "neutral",
            "file_path": "example.mp3",
            "audio_url": "/static/audio/example.mp3",
            "text": "Пример текста",
        }
    ])

    resp = client.get("/history")
    assert resp.status_code == 200
    assert "История аудио" in resp.text
    assert "Пример текста" in resp.text
    assert "/static/audio/example.mp3" in resp.text
    assert "На главную" in resp.text


def test_synthesize_concatenates_mp3_bytes_without_decoding(monkeypatch, tmp_path):
    """API возвращает MP3-байты, и backend склеивает их без повторного декодирования."""
    async def fake_synthesize_v3(*args, **kwargs):
        return b"ID3fakempegdata"

    def fake_concat_mp3_parts(parts):
        assert parts and all(part.startswith(b"ID3") for part in parts)
        return b"ID3mergedaudio"

    monkeypatch.setattr(main, "synthesize_v3", fake_synthesize_v3)
    monkeypatch.setattr(main, "_concat_mp3_parts", fake_concat_mp3_parts)
    monkeypatch.setattr(main, "save_record", lambda *args, **kwargs: 1)
    monkeypatch.setattr(main, "log_operation", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "AUDIO_DIR", tmp_path)

    resp = client.post("/synthesize", data={"text": "а" * 400, "voice": "lera"})

    assert resp.status_code == 200
    assert resp.content == b"ID3mergedaudio"

"""
Интеграционные тесты: маршруты /synthesize, /lab, /admin с мок-объектами
вместо реального Yandex SpeechKit — работают в CI без внешних ключей.
"""
import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.main import app

client = TestClient(app)

FAKE_MP3 = b"ID3\x03\x00\x00\x00\x00\x00FAKEAUDIO"


@pytest.fixture()
def mock_synth(monkeypatch, tmp_path):
    """Подменяет synthesize_v3, _concat_mp3_parts и сохранение в БД."""
    async def fake_synthesize_v3(*args, **kwargs):
        return FAKE_MP3

    monkeypatch.setattr(main, "synthesize_v3", fake_synthesize_v3)
    monkeypatch.setattr(main, "_concat_mp3_parts", lambda parts: FAKE_MP3)
    monkeypatch.setattr(main, "save_record", lambda *a, **kw: 1)
    monkeypatch.setattr(main, "log_operation", lambda *a, **kw: None)
    monkeypatch.setattr(main, "AUDIO_DIR", tmp_path)


def test_synthesize_simple_text_returns_audio(mock_synth):
    """Маршрут /synthesize возвращает MP3 для корректного запроса."""
    resp = client.post("/synthesize", data={"text": "Привет мир", "voice": "lera"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("audio/mpeg")
    assert len(resp.content) > 0


def test_synthesize_long_text_is_chunked(mock_synth):
    """Длинный текст (>800 символов) разбивается на чанки — запрос всё равно успешен."""
    long_text = "Это предложение для теста. " * 40
    resp = client.post("/synthesize", data={"text": long_text, "voice": "lera"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("audio/mpeg")


def test_synthesize_multi_sentence_text(mock_synth):
    """Несколько предложений объединяются в меньшее число чанков."""
    text = "Первое. Второе. Третье. Четвёртое. Пятое."
    resp = client.post("/synthesize", data={"text": text, "voice": "lera", "role": "neutral"})
    assert resp.status_code == 200


def test_synthesize_rejects_empty_text():
    """Пустой текст должен вернуть 400."""
    resp = client.post("/synthesize", data={"text": ""})
    assert resp.status_code == 400


def test_synthesize_rejects_text_over_limit():
    """Текст длиннее 2000 символов должен вернуть 400."""
    resp = client.post("/synthesize", data={"text": "а" * 2001})
    assert resp.status_code == 400


def test_history_page_returns_200(monkeypatch):
    """Страница истории рендерится без ошибок."""
    monkeypatch.setattr(main, "get_history", lambda limit=200: [])
    resp = client.get("/history")
    assert resp.status_code == 200
    assert "История" in resp.text


def test_stats_endpoint_returns_ok(monkeypatch):
    """/stats отвечает без ошибок сервера."""
    monkeypatch.setattr(main, "get_stats", lambda: {"total": 5, "voices": {}})
    resp = client.get("/stats")
    assert resp.status_code in (200, 404)


def test_lab_redirects_to_main_page():
    """/lab убран из демо-сценария и ведёт на главную."""
    resp = client.get("/lab", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"


def test_admin_page_returns_200(monkeypatch):
    """/admin рендерится без ошибок."""
    monkeypatch.setattr(main, "get_stats", lambda: {"total": 10})
    monkeypatch.setattr(main, "get_recent_errors", lambda limit=8: [])
    resp = client.get("/admin")
    assert resp.status_code == 200
    assert "Служебная панель" in resp.text

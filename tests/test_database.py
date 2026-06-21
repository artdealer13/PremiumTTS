"""Тесты для app/database.py — работают без сети и без Yandex API."""
import pytest
from pathlib import Path

from app.database import init_db, save_record, get_history, delete_record, clear_history


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    """Каждый тест получает чистую временную базу данных."""
    monkeypatch.setattr("app.database.DB_PATH", tmp_path / "test.db")
    init_db()


def test_save_and_retrieve():
    save_record("Привет мир", "lera", "neutral", "/audio/test.mp3")
    rows = get_history()
    assert len(rows) == 1
    assert rows[0]["text_preview"] == "Привет мир"
    assert rows[0]["voice"] == "lera"


def test_history_newest_first():
    save_record("первый", "lera", "neutral", "/a.mp3")
    save_record("второй", "dasha", "friendly", "/b.mp3")
    rows = get_history()
    assert rows[0]["text_preview"] == "второй"  # ORDER BY id DESC


def test_delete_record():
    rid = save_record("удалить меня", "lera", "neutral", "/del.mp3")
    path = delete_record(rid)
    assert path == "del.mp3"
    assert len(get_history()) == 0


def test_delete_nonexistent_returns_none():
    assert delete_record(9999) is None


def test_clear_history_returns_paths():
    save_record("один", "lera", "neutral", "/a.mp3")
    save_record("два", "lera", "neutral", "/b.mp3")
    paths = clear_history()
    assert set(paths) == {"a.mp3", "b.mp3"}
    assert len(get_history()) == 0


def test_text_preview_truncated_at_400():
    long_text = "х" * 500
    save_record(long_text, "lera", "neutral", "/x.mp3")
    rows = get_history()
    assert len(rows[0]["text_preview"]) == 400

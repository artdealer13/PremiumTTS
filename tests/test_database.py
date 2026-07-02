"""Тесты для app/database.py — работают без сети и без Yandex API."""
import pytest
from pathlib import Path

from app.database import (
    init_db, save_record, get_history, get_favorites, search_history,
    delete_record, clear_history, toggle_favorite,
    create_folder, get_folders, get_folder_items, move_to_folder, delete_folder,
)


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


def test_history_longest_first():
    save_record("коротко", "lera", "neutral", "/a.mp3")
    save_record("это заметно длиннее", "lera", "neutral", "/b.mp3")
    rows = get_history(sort_by="long")
    assert rows[0]["text_preview"] == "это заметно длиннее"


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


def test_text_preview_truncated_at_2000():
    long_text = "х" * 2500
    save_record(long_text, "lera", "neutral", "/x.mp3")
    rows = get_history()
    assert len(rows[0]["text_preview"]) == 2000


def test_toggle_favorite():
    rid = save_record("избранное", "lera", "neutral", "/fav.mp3")
    assert toggle_favorite(rid) is True
    rows = get_history()
    assert rows[0]["is_favorite"] == 1
    assert toggle_favorite(rid) is False
    rows = get_history()
    assert rows[0]["is_favorite"] == 0


def test_get_favorites_filters():
    save_record("обычная", "lera", "neutral", "/a.mp3")
    rid = save_record("любимая", "lera", "neutral", "/b.mp3")
    toggle_favorite(rid)
    favs = get_favorites()
    assert len(favs) == 1
    assert favs[0]["text_preview"] == "любимая"


def test_search_history_finds_match():
    save_record("уникальный текст", "lera", "neutral", "/s.mp3")
    save_record("другой", "lera", "neutral", "/o.mp3")
    results = search_history("уникальный")
    assert len(results) == 1
    assert "уникальный" in results[0]["text_preview"]


def test_create_and_list_folders():
    fid = create_folder("Тестовая")
    assert fid is not None
    folders = get_folders()
    assert any(f["name"] == "Тестовая" for f in folders)


def test_move_to_folder():
    rid = save_record("в папку", "lera", "neutral", "/f.mp3")
    fid = create_folder("Папка1")
    move_to_folder(rid, fid)
    items = get_folder_items(fid)
    assert len(items) == 1
    assert items[0]["text_preview"] == "в папку"


def test_delete_folder_keeps_records():
    rid = save_record("сохранить", "lera", "neutral", "/k.mp3")
    fid = create_folder("Удалить")
    move_to_folder(rid, fid)
    delete_folder(fid)
    rows = get_history()
    assert any(r["text_preview"] == "сохранить" for r in rows)
    assert len(get_folders()) == 0



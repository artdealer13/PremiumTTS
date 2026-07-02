"""Simple sqlite3-backed history for Magnolia TTS.

Stores synthesis history in sqlite3 with a stable schema.
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from .runtime_paths import get_app_root

BASE_DIR = get_app_root()
DB_PATH = BASE_DIR / "history.db"
_log = logging.getLogger(__name__)


def _conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row  # доступ к полям по имени, не по индексу
    return conn


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(history)")
        columns = {row[1] for row in cur.fetchall()}
        if columns and "file_path" not in columns:
            cur.execute("ALTER TABLE history RENAME TO history_old")
            cur.execute(
                """
                CREATE TABLE history (
                    id INTEGER PRIMARY KEY,
                    ts TEXT,
                    text_preview TEXT,
                    voice TEXT,
                    role TEXT,
                    file_path TEXT,
                    is_favorite INTEGER DEFAULT 0
                )
                """
            )
            cur.execute(
                """
                INSERT INTO history (id, ts, text_preview, voice, role, file_path, is_favorite)
                SELECT id, ts, text_preview, voice, role, COALESCE(file_path, filename), 0
                FROM history_old
                """
            )
            cur.execute("DROP TABLE history_old")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY,
                ts TEXT,
                text_preview TEXT,
                voice TEXT,
                role TEXT,
                file_path TEXT,
                is_favorite INTEGER DEFAULT 0,
                folder_id INTEGER DEFAULT NULL
            )
            """
        )

        # Добавляем колонку is_favorite если её нет
        if columns and "is_favorite" not in columns:
            cur.execute("ALTER TABLE history ADD COLUMN is_favorite INTEGER DEFAULT 0")

        # Добавляем колонку folder_id если её нет
        if columns and "folder_id" not in columns:
            cur.execute("ALTER TABLE history ADD COLUMN folder_id INTEGER DEFAULT NULL")

        # Папки для организации аудио
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS folders (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.commit()


def save_record(text_preview: str, voice: str, role: str, file_path: str) -> int:
    ts = datetime.now(timezone.utc).isoformat()
    safe_file_name = Path(file_path).name
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO history (ts, text_preview, voice, role, file_path) VALUES (?, ?, ?, ?, ?)",
            (ts, text_preview[:2000], voice, role, safe_file_name),
        )
        conn.commit()
        return cur.lastrowid


def get_history(limit: int = 200, sort_by: str = "new") -> list[dict]:
    with _conn() as conn:
        cur = conn.cursor()
        if sort_by == "old":
            query = "SELECT id, ts, text_preview, voice, role, file_path, is_favorite FROM history ORDER BY ts ASC LIMIT ?"
        elif sort_by == "long":
            query = "SELECT id, ts, text_preview, voice, role, file_path, is_favorite FROM history ORDER BY LENGTH(text_preview) DESC, ts DESC LIMIT ?"
        else:  # new (default)
            query = "SELECT id, ts, text_preview, voice, role, file_path, is_favorite FROM history ORDER BY is_favorite DESC, ts DESC LIMIT ?"

        cur.execute(query, (limit,))
        return [dict(r) for r in cur.fetchall()]


def get_favorites(limit: int = 200) -> list[dict]:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, ts, text_preview, voice, role, file_path, is_favorite FROM history "
            "WHERE is_favorite = 1 ORDER BY ts DESC LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]


def search_history(query: str, limit: int = 200) -> list[dict]:
    """Поиск записей по тексту (без учёта регистра)."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, ts, text_preview, voice, role, file_path, is_favorite FROM history "
            "WHERE text_preview LIKE ? ORDER BY is_favorite DESC, ts DESC LIMIT ?",
            (f"%{query}%", limit),
        )
        return [dict(r) for r in cur.fetchall()]


def toggle_favorite(record_id: int) -> bool:
    """Переключить избранное (True = теперь избранное)."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT is_favorite FROM history WHERE id = ?", (record_id,))
        row = cur.fetchone()
        if not row:
            return False
        new_state = 1 - (row[0] or 0)
        cur.execute("UPDATE history SET is_favorite = ? WHERE id = ?", (new_state, record_id))
        conn.commit()
        return bool(new_state)


def delete_record(record_id: int) -> str | None:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT file_path FROM history WHERE id = ?", (record_id,))
        row = cur.fetchone()
        if not row:
            return None
        file_path = row[0]
        cur.execute("DELETE FROM history WHERE id = ?", (record_id,))
        conn.commit()
        return file_path


def clear_history() -> list[str]:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT file_path FROM history")
        rows = cur.fetchall()
        filenames = [r[0] for r in rows if r and r[0]]
        cur.execute("DELETE FROM history")
        conn.commit()
    return filenames


# ---------- папки ------------------------------------------------

def create_folder(name: str) -> int | None:
    """Создать папку. Возвращает ID или None если уже существует."""
    name = name.strip()
    if not name or len(name) > 50:
        return None
    ts = datetime.now(timezone.utc).isoformat()
    try:
        with _conn() as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO folders (name, created_at) VALUES (?, ?)", (name, ts))
            conn.commit()
            return cur.lastrowid
    except Exception:
        return None


def get_folders() -> list[dict]:
    """Получить все папки."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, name FROM folders ORDER BY name ASC")
        return [dict(r) for r in cur.fetchall()]


def get_folder_items(folder_id: int) -> list[dict]:
    """Получить файлы в папке."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, ts, text_preview, voice, role, file_path, is_favorite FROM history "
            "WHERE folder_id = ? ORDER BY ts DESC",
            (folder_id,)
        )
        return [dict(r) for r in cur.fetchall()]


def move_to_folder(record_id: int, folder_id: int) -> bool:
    """Переместить файл в папку."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE history SET folder_id = ? WHERE id = ?", (folder_id, record_id))
        conn.commit()
        return True


def delete_folder(folder_id: int) -> bool:
    """Удалить папку (файлы остаются в корне)."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE history SET folder_id = NULL WHERE folder_id = ?", (folder_id,))
        cur.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
        conn.commit()
        return True

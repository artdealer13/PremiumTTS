"""Simple sqlite3-backed history for Magnolia TTS.

Stores synthesis history in sqlite3 with a stable schema.
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent.parent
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
                    file_path TEXT
                )
                """
            )
            cur.execute(
                """
                INSERT INTO history (id, ts, text_preview, voice, role, file_path)
                SELECT id, ts, text_preview, voice, role, COALESCE(file_path, filename)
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
                file_path TEXT
            )
            """
        )
        # Журнал операций — новая таблица
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS operations_log (
                id        INTEGER PRIMARY KEY,
                ts        TEXT NOT NULL,
                action    TEXT NOT NULL,
                status    TEXT NOT NULL,
                details   TEXT,
                error_msg TEXT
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
            (ts, text_preview[:400], voice, role, safe_file_name),
        )
        conn.commit()
        return cur.lastrowid


def get_history(limit: int = 200) -> list[dict]:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, ts, text_preview, voice, role, file_path FROM history ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]


def search_history(query: str, limit: int = 200) -> list[dict]:
    """Поиск записей по тексту (без учёта регистра)."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, ts, text_preview, voice, role, file_path FROM history "
            "WHERE text_preview LIKE ? ORDER BY id DESC LIMIT ?",
            (f"%{query}%", limit),
        )
        return [dict(r) for r in cur.fetchall()]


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


# ---------- журнал операций ------------------------------------------------

def log_operation(action: str, status: str, details: str = "", error_msg: str = "") -> None:
    """Записывает одну строку в журнал операций."""
    ts = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO operations_log (ts, action, status, details, error_msg) VALUES (?, ?, ?, ?, ?)",
            (ts, action, status, details[:300], error_msg[:500]),
        )
        conn.commit()


def get_recent_log(limit: int = 50) -> list[dict]:
    """Последние записи журнала операций."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, ts, action, status, details, error_msg "
            "FROM operations_log ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]


# ---------- статистика -------------------------------------------------------

def get_stats() -> dict:
    """Агрегированная статистика из таблицы history."""
    with _conn() as conn:
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) as total FROM history")
        total = cur.fetchone()["total"] or 0

        cur.execute(
            "SELECT voice, COUNT(*) as cnt FROM history GROUP BY voice ORDER BY cnt DESC"
        )
        by_voice = [dict(r) for r in cur.fetchall()]

        cur.execute(
            """
            SELECT DATE(ts) as day, COUNT(*) as cnt
            FROM   history
            WHERE  ts >= datetime('now', '-7 days')
            GROUP  BY day
            ORDER  BY day
            """
        )
        activity = [dict(r) for r in cur.fetchall()]

        cur.execute("SELECT SUM(LENGTH(text_preview)) as chars FROM history")
        row = cur.fetchone()
        total_chars = row["chars"] or 0

    return {
        "total":       total,
        "by_voice":    by_voice,
        "activity":    activity,
        "total_chars": total_chars,
    }


def get_recent_errors(limit: int = 10) -> list[dict]:
    """Returns recent log entries that are errors or warnings (non-success)."""
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, ts, action, status, details, error_msg
            FROM operations_log
            WHERE status != 'успех' OR error_msg != ''
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]

"""SQLite database for TTS synthesis history (coursework)."""
import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Optional

DATABASE_PATH = Path(__file__).parent.parent / "tts_database.db"


def _connect(row_factory: bool = False) -> sqlite3.Connection:
    """Create SQLite connection with production-safe pragmas."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    if row_factory:
        conn.row_factory = sqlite3.Row
    return conn


def init_database() -> None:
    """Создать таблицы при первом запуске."""
    conn = _connect()
    cursor = conn.cursor()

    # Таблица пользователей (по session_id)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Таблица аудиофайлов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audio_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            filename TEXT NOT NULL,
            text_preview TEXT,
            voice TEXT NOT NULL,
            language TEXT NOT NULL,
            format TEXT DEFAULT 'mp3',
            file_size INTEGER,
            duration_ms INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Таблица логов синтеза
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS synthesis_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            text_length INTEGER NOT NULL,
            processing_time_ms INTEGER,
            status TEXT NOT NULL,
            error_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Hot-path indexes for session, chronology, and status queries
    cursor.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_session_id ON users(session_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_audio_files_user_created ON audio_files(user_id, created_at DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_audio_files_created ON audio_files(created_at DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_synthesis_logs_user_created ON synthesis_logs(user_id, created_at DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_synthesis_logs_status_created ON synthesis_logs(status, created_at DESC)"
    )

    conn.commit()
    conn.close()


def get_or_create_user(session_id: str) -> int:
    """Получить или создать пользователя по session_id."""
    conn = _connect()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM users WHERE session_id = ?", (session_id,))
    result = cursor.fetchone()

    if result:
        user_id = result[0]
    else:
        cursor.execute("INSERT INTO users (session_id) VALUES (?)", (session_id,))
        user_id = cursor.lastrowid
        conn.commit()

    conn.close()
    return user_id


def save_audio_file(
    user_id: int,
    filename: str,
    text_preview: str,
    voice: str,
    language: str,
    format: str,
    file_size: int,
    duration_ms: Optional[int] = None,
) -> None:
    """Сохранить информацию об аудиофайле."""
    conn = _connect()
    cursor = conn.cursor()

    preview = (text_preview or "")[:100]
    cursor.execute("""
        INSERT INTO audio_files (user_id, filename, text_preview, voice, language, format, file_size, duration_ms)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, filename, preview, voice, language, format, file_size, duration_ms))

    conn.commit()
    conn.close()


def log_synthesis(
    user_id: int,
    text_length: int,
    processing_time_ms: int,
    status: str,
    error_message: Optional[str] = None,
) -> None:
    """Записать лог синтеза."""
    conn = _connect()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO synthesis_logs (user_id, text_length, processing_time_ms, status, error_message)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, text_length, processing_time_ms, status, error_message))

    conn.commit()
    conn.close()


def get_user_files(user_id: int) -> List[Dict[str, Any]]:
    """Получить файлы пользователя."""
    conn = _connect(row_factory=True)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM audio_files
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (user_id,))

    files = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return files


def get_user_stats(user_id: int) -> Dict[str, Any]:
    """Получить статистику пользователя."""
    conn = _connect()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*) as total_syntheses,
            SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as successful,
            SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END) as failed,
            AVG(processing_time_ms) as avg_time_ms,
            SUM(text_length) as total_characters
        FROM synthesis_logs
        WHERE user_id = ?
    """, (user_id,))

    row = cursor.fetchone()
    conn.close()

    return {
        "total_syntheses": row[0] or 0,
        "successful": row[1] or 0,
        "failed": row[2] or 0,
        "avg_time_ms": int(row[3]) if row[3] else 0,
        "total_characters": row[4] or 0,
    }

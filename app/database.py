"""SQLite database for TTS synthesis history (coursework)."""

import sqlite3
from pathlib import Path
from typing import List, Optional, TypedDict

import aiosqlite
from loguru import logger

DATABASE_PATH = Path(__file__).parent.parent / "tts_database.db"


class AudioFileRecord(TypedDict):
    """Type-safe audio file record."""

    id: int
    user_id: int
    filename: str
    text_preview: Optional[str]
    voice: str
    language: str
    format: str
    output_type: str
    file_size: int
    duration_ms: Optional[int]
    request_id: Optional[str]
    status: str
    created_at: str


class UserStatsRecord(TypedDict):
    """Type-safe user statistics record."""

    total_syntheses: int
    successful: int
    failed: int
    avg_time_ms: int
    total_characters: int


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


async def _aconnect(row_factory: bool = False) -> aiosqlite.Connection:
    """Create async SQLite connection with production-safe pragmas."""
    conn = await aiosqlite.connect(DATABASE_PATH)
    await conn.execute("PRAGMA journal_mode=WAL")
    await conn.execute("PRAGMA synchronous=NORMAL")
    await conn.execute("PRAGMA busy_timeout=5000")
    await conn.execute("PRAGMA foreign_keys=ON")
    if row_factory:
        conn.row_factory = aiosqlite.Row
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
            output_type TEXT NOT NULL DEFAULT 'combined',
            file_size INTEGER,
            duration_ms INTEGER,
            request_id TEXT,
            status TEXT NOT NULL DEFAULT 'ready',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Backward-compatible migration for existing databases
    try:
        cursor.execute(
            "ALTER TABLE audio_files ADD COLUMN output_type TEXT NOT NULL DEFAULT 'combined'"
        )
    except sqlite3.OperationalError as e:
        if "duplicate column name" not in str(e).lower():
            raise

    try:
        cursor.execute("ALTER TABLE audio_files ADD COLUMN request_id TEXT")
    except sqlite3.OperationalError as e:
        if "duplicate column name" not in str(e).lower():
            raise

    try:
        cursor.execute("ALTER TABLE audio_files ADD COLUMN status TEXT NOT NULL DEFAULT 'ready'")
    except sqlite3.OperationalError as e:
        if "duplicate column name" not in str(e).lower():
            raise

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
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_session_id ON users(session_id)")
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_audio_files_user_created ON audio_files(user_id, created_at DESC)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audio_files_filename ON audio_files(filename)")
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_audio_files_user_output_created ON audio_files(user_id, output_type, created_at DESC)"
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
    """Получить или создать пользователя по session_id.

    Uses INSERT OR IGNORE for atomic idempotency under concurrent access.
    """
    conn = _connect()
    try:
        cursor = conn.cursor()

        # Atomic: INSERT OR IGNORE ensures idempotency
        cursor.execute("INSERT OR IGNORE INTO users (session_id) VALUES (?)", (session_id,))
        conn.commit()

        # Now guaranteed to exist
        cursor.execute("SELECT id FROM users WHERE session_id = ?", (session_id,))
        result = cursor.fetchone()
        if not result:
            raise RuntimeError(f"User creation failed for session_id={session_id}")

        return result[0]
    except sqlite3.Error as e:
        logger.error(f"Database error in get_or_create_user: {e}", exc_info=True)
        raise
    finally:
        conn.close()


async def async_get_or_create_user(session_id: str) -> int:
    """Async version of get_or_create_user.

    Uses INSERT OR IGNORE for atomic idempotency under concurrent access.
    """
    conn = await _aconnect()
    try:
        # Atomic: INSERT OR IGNORE ensures idempotency
        await conn.execute("INSERT OR IGNORE INTO users (session_id) VALUES (?)", (session_id,))
        await conn.commit()

        # Now guaranteed to exist
        cursor = await conn.execute("SELECT id FROM users WHERE session_id = ?", (session_id,))
        result = await cursor.fetchone()
        if not result:
            raise RuntimeError(f"User creation failed for session_id={session_id}")

        return result[0]
    except Exception as e:
        logger.error(f"Database error in async_get_or_create_user: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


def save_audio_file(
    user_id: Optional[int],
    filename: str,
    text_preview: str,
    voice: str,
    language: str,
    format: str,
    file_size: int,
    output_type: str = "combined",
    duration_ms: Optional[int] = None,
    request_id: Optional[str] = None,
    status: str = "ready",
) -> None:
    """Сохранить информацию об аудиофайле."""
    conn = _connect()
    try:
        cursor = conn.cursor()

        preview = (text_preview or "")[:100]
        cursor.execute(
            """
            INSERT INTO audio_files (user_id, filename, text_preview, voice, language, format, output_type, file_size, duration_ms, request_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                user_id,
                filename,
                preview,
                voice,
                language,
                format,
                output_type,
                file_size,
                duration_ms,
                request_id,
                status,
            ),
        )

        conn.commit()
    except sqlite3.Error as e:
        logger.error(f"Database error in save_audio_file: {e}", exc_info=True)
        raise
    finally:
        conn.close()


async def async_save_audio_file(
    user_id: Optional[int],
    filename: str,
    text_preview: str,
    voice: str,
    language: str,
    format: str,
    file_size: int,
    output_type: str = "combined",
    duration_ms: Optional[int] = None,
    request_id: Optional[str] = None,
    status: str = "ready",
) -> None:
    """Async version of save_audio_file."""
    conn = await _aconnect()
    try:
        preview = (text_preview or "")[:100]
        await conn.execute(
            """
        INSERT INTO audio_files (user_id, filename, text_preview, voice, language, format, output_type, file_size, duration_ms, request_id, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
            (
                user_id,
                filename,
                preview,
                voice,
                language,
                format,
                output_type,
                file_size,
                duration_ms,
                request_id,
                status,
            ),
        )
        await conn.commit()
    except Exception as e:
        logger.error(f"Database error in async_save_audio_file: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


def log_synthesis(
    user_id: int,
    text_length: int,
    processing_time_ms: int,
    status: str,
    error_message: Optional[str] = None,
) -> None:
    """Записать лог синтеза."""
    conn = _connect()
    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO synthesis_logs (user_id, text_length, processing_time_ms, status, error_message)
            VALUES (?, ?, ?, ?, ?)
        """,
            (user_id, text_length, processing_time_ms, status, error_message),
        )

        conn.commit()
    except sqlite3.Error as e:
        logger.error(f"Database error in log_synthesis: {e}", exc_info=True)
        raise
    finally:
        conn.close()


async def async_log_synthesis(
    user_id: int,
    text_length: int,
    processing_time_ms: int,
    status: str,
    error_message: Optional[str] = None,
) -> None:
    """Async version of log_synthesis."""
    conn = await _aconnect()
    try:
        await conn.execute(
            """
        INSERT INTO synthesis_logs (user_id, text_length, processing_time_ms, status, error_message)
        VALUES (?, ?, ?, ?, ?)
    """,
            (user_id, text_length, processing_time_ms, status, error_message),
        )
        await conn.commit()
    except Exception as e:
        logger.error(f"Database error in async_log_synthesis: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


def get_user_files(user_id: int) -> List[AudioFileRecord]:
    """Получить файлы пользователя."""
    conn = _connect(row_factory=True)
    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM audio_files
            WHERE user_id = ?
            ORDER BY created_at DESC
        """,
            (user_id,),
        )

        files = [dict(row) for row in cursor.fetchall()]
        return files  # type: ignore
    except sqlite3.Error as e:
        logger.error(f"Database error in get_user_files: {e}", exc_info=True)
        raise
    finally:
        conn.close()


async def async_get_user_files(user_id: int) -> List[AudioFileRecord]:
    """Async version of get_user_files."""
    conn = await _aconnect(row_factory=True)
    try:
        cursor = await conn.execute(
            """
        SELECT * FROM audio_files
        WHERE user_id = ?
        ORDER BY created_at DESC
    """,
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]  # type: ignore
    except Exception as e:
        logger.error(f"Database error in async_get_user_files: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


async def async_get_recent_audio_files(limit: int = 300) -> List[AudioFileRecord]:
    """Get recent audio files across all users, newest first."""
    conn = await _aconnect(row_factory=True)
    try:
        cursor = await conn.execute(
            """
        SELECT * FROM audio_files
        ORDER BY created_at DESC
        LIMIT ?
    """,
            (max(1, int(limit)),),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]  # type: ignore
    except Exception as e:
        logger.error(f"Database error in async_get_recent_audio_files: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


async def async_count_audio_files() -> int:
    """Return total count of indexed audio file rows."""
    conn = await _aconnect()
    try:
        cursor = await conn.execute("SELECT COUNT(*) FROM audio_files")
        row = await cursor.fetchone()
        return int(row[0] if row else 0)
    except Exception as e:
        logger.error(f"Database error in async_count_audio_files: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


async def async_get_audio_file_by_filename(filename: str) -> Optional[AudioFileRecord]:
    """Return latest audio file index row by filename."""
    conn = await _aconnect(row_factory=True)
    try:
        cursor = await conn.execute(
            """
        SELECT * FROM audio_files
        WHERE filename = ?
        ORDER BY created_at DESC, id DESC
        LIMIT 1
    """,
            (filename,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None  # type: ignore
    except Exception as e:
        logger.error(f"Database error in async_get_audio_file_by_filename: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


async def async_update_audio_file_state(
    row_id: int,
    *,
    status: str,
    file_size: Optional[int] = None,
    duration_ms: Optional[int] = None,
) -> None:
    """Update status and optional file metadata for an indexed row."""
    conn = await _aconnect()
    try:
        await conn.execute(
            """
        UPDATE audio_files
        SET status = ?,
            file_size = COALESCE(?, file_size),
            duration_ms = COALESCE(?, duration_ms)
        WHERE id = ?
    """,
            (status, file_size, duration_ms, row_id),
        )
        await conn.commit()
    except Exception as e:
        logger.error(f"Database error in async_update_audio_file_state: {e}", exc_info=True)
        raise
    finally:
        await conn.close()


def get_user_stats(user_id: int) -> UserStatsRecord:
    """Получить статистику пользователя."""
    conn = _connect()
    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                COALESCE(COUNT(*), 0) as total_syntheses,
                COALESCE(SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END), 0) as successful,
                COALESCE(SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END), 0) as failed,
                COALESCE(CAST(AVG(processing_time_ms) AS INTEGER), 0) as avg_time_ms,
                COALESCE(SUM(text_length), 0) as total_characters
            FROM synthesis_logs
            WHERE user_id = ?
        """,
            (user_id,),
        )

        row = cursor.fetchone()
        if not row:
            return {
                "total_syntheses": 0,
                "successful": 0,
                "failed": 0,
                "avg_time_ms": 0,
                "total_characters": 0,
            }

        return {
            "total_syntheses": row[0],
            "successful": row[1],
            "failed": row[2],
            "avg_time_ms": row[3],
            "total_characters": row[4],
        }
    except sqlite3.Error as e:
        logger.error(f"Database error in get_user_stats: {e}", exc_info=True)
        raise
    finally:
        conn.close()


async def async_get_user_stats(user_id: int) -> UserStatsRecord:
    """Async version of get_user_stats."""
    conn = await _aconnect()
    try:
        cursor = await conn.execute(
            """
        SELECT
            COALESCE(COUNT(*), 0) as total_syntheses,
            COALESCE(SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END), 0) as successful,
            COALESCE(SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END), 0) as failed,
            COALESCE(CAST(AVG(processing_time_ms) AS INTEGER), 0) as avg_time_ms,
            COALESCE(SUM(text_length), 0) as total_characters
        FROM synthesis_logs
        WHERE user_id = ?
    """,
            (user_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return {
                "total_syntheses": 0,
                "successful": 0,
                "failed": 0,
                "avg_time_ms": 0,
                "total_characters": 0,
            }

        return {
            "total_syntheses": row[0],
            "successful": row[1],
            "failed": row[2],
            "avg_time_ms": row[3],
            "total_characters": row[4],
        }
    except Exception as e:
        logger.error(f"Database error in async_get_user_stats: {e}", exc_info=True)
        raise
    finally:
        await conn.close()

"""Tests for app.database — SQLite init, users, audio_files, synthesis_logs."""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import app.database as db


class TestDatabase(unittest.TestCase):
    """Use a temporary database file so we don't touch tts_database.db."""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db_path = Path(self.tmp.name)
        self._original_path = db.DATABASE_PATH
        db.DATABASE_PATH = self.db_path

    def tearDown(self):
        db.DATABASE_PATH = self._original_path
        if self.db_path.exists():
            self.db_path.unlink()

    def test_init_database_creates_tables(self):
        db.init_database()
        conn = __import__("sqlite3").connect(db.DATABASE_PATH)
        cur = conn.cursor()
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [r[0] for r in cur.fetchall()]
        conn.close()
        self.assertIn("users", tables)
        self.assertIn("audio_files", tables)
        self.assertIn("synthesis_logs", tables)

    def test_init_database_sets_pragmas_and_indexes(self):
        db.init_database()
        sqlite3 = __import__("sqlite3")
        conn = sqlite3.connect(db.DATABASE_PATH)
        cur = conn.cursor()

        cur.execute("PRAGMA journal_mode")
        journal_mode = (cur.fetchone() or [""])[0]
        self.assertEqual(str(journal_mode).lower(), "wal")

        cur.execute("PRAGMA busy_timeout")
        busy_timeout = (cur.fetchone() or [0])[0]
        self.assertGreaterEqual(int(busy_timeout), 5000)

        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%' ORDER BY name"
        )
        indexes = {row[0] for row in cur.fetchall()}
        conn.close()

        self.assertIn("idx_users_session_id", indexes)
        self.assertIn("idx_audio_files_user_created", indexes)
        self.assertIn("idx_synthesis_logs_user_created", indexes)
        self.assertIn("idx_synthesis_logs_status_created", indexes)

    def test_get_or_create_user_creates_and_returns_same_id(self):
        db.init_database()
        uid1 = db.get_or_create_user("session-abc")
        self.assertIsInstance(uid1, int)
        self.assertGreater(uid1, 0)
        uid2 = db.get_or_create_user("session-abc")
        self.assertEqual(uid1, uid2)
        uid3 = db.get_or_create_user("session-xyz")
        self.assertNotEqual(uid1, uid3)

    def test_save_audio_file_and_get_user_files(self):
        db.init_database()
        user_id = db.get_or_create_user("s1")
        db.save_audio_file(
            user_id=user_id,
            filename="RU_oksana_20250101_120000.mp3",
            text_preview="Привет мир",
            voice="oksana",
            language="ru-RU",
            format="mp3",
            file_size=1024,
        )
        files = db.get_user_files(user_id)
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0]["filename"], "RU_oksana_20250101_120000.mp3")
        self.assertEqual(files[0]["text_preview"], "Привет мир")
        self.assertEqual(files[0]["voice"], "oksana")
        self.assertEqual(files[0]["language"], "ru-RU")
        self.assertEqual(files[0]["file_size"], 1024)
        self.assertIn("created_at", files[0])

    def test_log_synthesis_and_get_user_stats(self):
        db.init_database()
        user_id = db.get_or_create_user("s2")
        db.log_synthesis(
            user_id=user_id,
            text_length=100,
            processing_time_ms=500,
            status="success",
        )
        db.log_synthesis(
            user_id=user_id,
            text_length=50,
            processing_time_ms=200,
            status="error",
            error_message="timeout",
        )
        stats = db.get_user_stats(user_id)
        self.assertEqual(stats["total_syntheses"], 2)
        self.assertEqual(stats["successful"], 1)
        self.assertEqual(stats["failed"], 1)
        self.assertEqual(stats["total_characters"], 150)
        self.assertGreaterEqual(stats["avg_time_ms"], 0)

    def test_get_user_files_empty_without_data(self):
        db.init_database()
        user_id = db.get_or_create_user("empty-user")
        files = db.get_user_files(user_id)
        self.assertEqual(files, [])

    def test_get_user_stats_zeros_without_data(self):
        db.init_database()
        user_id = db.get_or_create_user("no-logs")
        stats = db.get_user_stats(user_id)
        self.assertEqual(stats["total_syntheses"], 0)
        self.assertEqual(stats["successful"], 0)
        self.assertEqual(stats["failed"], 0)
        self.assertEqual(stats["avg_time_ms"], 0)
        self.assertEqual(stats["total_characters"], 0)

    def test_text_preview_truncated_to_100(self):
        db.init_database()
        user_id = db.get_or_create_user("long-preview")
        long_text = "a" * 200
        db.save_audio_file(
            user_id=user_id,
            filename="test.mp3",
            text_preview=long_text,
            voice="oksana",
            language="ru-RU",
            format="mp3",
            file_size=0,
        )
        files = db.get_user_files(user_id)
        self.assertEqual(len(files[0]["text_preview"]), 100)

    def test_async_get_or_create_user_and_files(self):
        async def _run():
            db.init_database()
            user_id = await db.async_get_or_create_user("async-user")
            await db.async_save_audio_file(
                user_id=user_id,
                filename="async_test.mp3",
                text_preview="async text",
                voice="oksana",
                language="ru-RU",
                format="mp3",
                file_size=321,
            )
            files = await db.async_get_user_files(user_id)
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0]["filename"], "async_test.mp3")

        asyncio.run(_run())

    def test_async_log_and_stats(self):
        async def _run():
            db.init_database()
            user_id = await db.async_get_or_create_user("async-stats")
            await db.async_log_synthesis(
                user_id=user_id,
                text_length=10,
                processing_time_ms=100,
                status="success",
            )
            stats = await db.async_get_user_stats(user_id)
            self.assertEqual(stats["total_syntheses"], 1)
            self.assertEqual(stats["successful"], 1)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

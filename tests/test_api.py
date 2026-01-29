"""API tests with mocked Yandex client — no real HTTP calls"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

sys.path.insert(0, str(Path(__file__).parent.parent))

# Fake service account for Config mock
FAKE_SA = {
    "service_account_id": "test_sa",
    "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK\n-----END PRIVATE KEY-----",
    "id": "key_id",
    "folder_id": "test_folder",
}


# Record (text, voice, language) for each synthesize call — used by voice-per-segment tests
SYNTHESIZE_CALLS = []


def _mock_yandex_client():
    m = MagicMock()
    m.get_iam_token = AsyncMock(return_value="fake_iam_token")
    def _record_synth(*args, **kwargs):
        SYNTHESIZE_CALLS.append((args[0], args[1], args[2]))  # text, voice, lang
        return b"\xff\xfb\x90\x00" + b"\x00" * 200
    m.synthesize = AsyncMock(side_effect=_record_synth)
    m.close = AsyncMock(return_value=None)
    return m


@patch("app.config.Config._load_service_account", return_value=FAKE_SA)
@patch("app.tts_service.YandexClient", side_effect=lambda _: _mock_yandex_client())
def _get_app(*args, **kwargs):
    from app.tts_service import app
    return app


def _client():
    from fastapi.testclient import TestClient
    app = _get_app()
    return TestClient(app)


class TestAPI(unittest.TestCase):
    """API endpoints — mocks only, no real Yandex calls"""

    @classmethod
    def setUpClass(cls):
        cls.client = _client()

    def setUp(self):
        SYNTHESIZE_CALLS.clear()

    def test_get_root(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers.get("content-type", ""))
        self.assertIn("MAgNOlia", r.text or "")

    def test_get_voices(self):
        r = self.client.get("/voices")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data.get("status"), "success")
        self.assertIn("voices", data)
        self.assertIn("supported_formats", data)
        self.assertIn("mp3", data["supported_formats"])

    def test_get_files(self):
        r = self.client.get("/files")
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(r.json(), list)

    def test_post_synthesize_premium_mocked(self):
        r = self.client.post(
            "/synthesize_premium",
            data={
                "text": "Привет",
                "voice": "oksana",
                "format": "mp3",
                "sampleRate": "48000",
                "language": "ru-RU",
            },
        )
        self.assertEqual(r.status_code, 200, r.text[:500] if r.text else "")
        self.assertIn("audio/", r.headers.get("content-type", ""))
        self.assertGreater(len(r.content), 0)

    def test_post_synthesize_mixed_two_voices_mocked(self):
        r = self.client.post(
            "/synthesize_premium",
            data={
                "text": "Привет. Hello world.",
                "voice": "oksana",
                "voiceRu": "oksana",
                "voiceEn": "john",
                "format": "mp3",
                "sampleRate": "48000",
                "language": "mixed",
            },
        )
        self.assertEqual(r.status_code, 200, r.text[:500] if r.text else "")
        self.assertIn("audio/", r.headers.get("content-type", ""))
        self.assertGreater(len(r.content), 0)

    def test_post_mixed_voice_en_restricted_to_john_lea(self):
        """Mixed mode: EN segments must use only safe voices (john/lea); unknown voiceEn falls back to john."""
        r = self.client.post(
            "/synthesize_premium",
            data={
                "text": "Привет. Hello world.",
                "voice": "oksana",
                "voiceRu": "oksana",
                "voiceEn": "alice",  # not in safe set — must be normalized to john
                "format": "mp3",
                "sampleRate": "48000",
                "language": "mixed",
            },
        )
        self.assertEqual(r.status_code, 200, r.text[:500] if r.text else "")
        en_calls = [(t, v, lang) for t, v, lang in SYNTHESIZE_CALLS if lang == "en-US"]
        self.assertGreater(len(en_calls), 0, "Expected at least one EN segment synthesized")
        for _text, voice, _lang in en_calls:
            self.assertIn(voice, ("john", "lea"), f"EN voice must be john or lea, got {voice}")

    def test_post_mixed_too_many_segments_rejected(self):
        """Mixed with >100 segments returns 400."""
        alternation = "Привет Hello " * 51
        r = self.client.post(
            "/synthesize_premium",
            data={
                "text": alternation,
                "voice": "oksana",
                "voiceRu": "oksana",
                "voiceEn": "john",
                "format": "mp3",
                "sampleRate": "48000",
                "language": "mixed",
            },
        )
        self.assertEqual(r.status_code, 400, r.text[:500] if r.text else "")
        self.assertIn("100", (r.json() or {}).get("detail", ""))

    def test_post_synthesize_empty_text_rejected(self):
        r = self.client.post(
            "/synthesize_premium",
            data={
                "text": "   ",
                "voice": "oksana",
                "format": "mp3",
                "sampleRate": "48000",
                "language": "ru-RU",
            },
        )
        self.assertIn(r.status_code, (400, 422), msg=r.text[:400] if r.text else "")

    def test_post_synthesize_invalid_format_rejected(self):
        r = self.client.post(
            "/synthesize_premium",
            data={
                "text": "Hi",
                "voice": "oksana",
                "format": "invalid_format",
                "sampleRate": "48000",
                "language": "ru-RU",
            },
        )
        self.assertIn(r.status_code, (400, 422))

    def test_delete_cleanup(self):
        r = self.client.delete("/files/cleanup?days=7")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data.get("status"), "success")
        self.assertIn("deleted_count", data)

    def test_delete_all(self):
        r = self.client.delete("/files/all")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data.get("status"), "success")

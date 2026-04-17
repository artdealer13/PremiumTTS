"""Web-layer contract tests: helper invariants and route wiring."""

import asyncio
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException
from starlette.responses import Response

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.http_presenters import build_cleanup_response, build_error_detail
from app.http_session import set_session_cookie
from app.http_validation import ensure_preview_language, normalize_output_type


FAKE_SA = {
    "service_account_id": "test_sa",
    "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK\n-----END PRIVATE KEY-----",
    "id": "key_id",
    "folder_id": "test_folder",
}


def _mock_yandex_client():
    client = MagicMock()
    client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    client.synthesize = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 100)
    client.synthesize_with_retry = AsyncMock(return_value=b"\xff\xfb\x90\x00" + b"\x00" * 100)
    client.close = AsyncMock(return_value=None)
    return client


@patch("app.config.Config._load_service_account", return_value=FAKE_SA)
@patch("app.yandex_client.YandexClient", side_effect=lambda cfg: _mock_yandex_client())
def _get_app(*args, **kwargs):
    from app.tts_service import app

    return app


class TestWebLayerContracts(unittest.TestCase):
    def test_error_detail_mapping_is_stable(self):
        self.assertEqual(build_error_detail(400, "bad")["code"], "VALIDATION_ERROR")
        self.assertEqual(build_error_detail(401, "auth")["code"], "YANDEX_AUTH")
        self.assertEqual(build_error_detail(500, "err")["code"], "SYNTHESIS_INTERNAL")
        self.assertEqual(build_error_detail(418, "teapot")["code"], "SYNTHESIS_ERROR")

    def test_cleanup_response_schema_is_stable(self):
        payload = build_cleanup_response(
            deleted_audio_count=2,
            deleted_temp_count=3,
            deleted_audio_size=2_000_000,
            deleted_temp_size=1_000_000,
        )
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["deleted_count"], 5)
        self.assertIn("deleted_audio_count", payload)
        self.assertIn("deleted_temp_count", payload)
        self.assertIn("deleted_size_mb", payload)
        self.assertIn("message", payload)

    def test_output_type_normalization_contract(self):
        self.assertEqual(normalize_output_type(None), "combined")
        self.assertEqual(normalize_output_type("combined"), "combined")
        self.assertEqual(normalize_output_type("separate"), "separate")
        self.assertEqual(normalize_output_type("SEPARATE"), "separate")
        self.assertEqual(normalize_output_type("unknown"), "combined")

    def test_preview_language_validation_contract(self):
        self.assertEqual(ensure_preview_language("ru-RU"), "ru-RU")
        self.assertEqual(ensure_preview_language("en-US"), "en-US")
        with self.assertRaises(HTTPException) as ctx:
            ensure_preview_language("de-DE")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_session_cookie_contract(self):
        response = Response(content="ok")
        set_session_cookie(response, "session-123")
        header = response.headers.get("set-cookie", "")
        self.assertIn("session_id=session-123", header)
        self.assertIn("Max-Age=31536000", header)

    def test_route_wiring_contains_expected_endpoints(self):
        try:
            app = _get_app()
        except ModuleNotFoundError as exc:
            if getattr(exc, "name", "") == "aiosqlite":
                self.skipTest("aiosqlite is not available in current python environment")
            raise
        routes = {route.path for route in app.router.routes}

        expected = {
            "/",
            "/manifest.webmanifest",
            "/sw.js",
            "/offline.html",
            "/demo/highlight",
            "/synthesize_premium",
            "/synthesize_v2",
            "/api/voice-preview/{voice_id}",
            "/files",
            "/files/cleanup",
            "/files/all",
            "/voices",
            "/api/history",
            "/api/stats",
        }
        self.assertTrue(expected.issubset(routes))

    def test_offline_shell_contract_is_present(self):
        root = Path(__file__).parent.parent
        template = (root / "templates" / "premium_index.html").read_text(encoding="utf-8")
        sw = (root / "static" / "sw.js").read_text(encoding="utf-8")
        offline = (root / "templates" / "offline.html").read_text(encoding="utf-8")

        self.assertIn('id="offlineShell"', template)
        self.assertIn('id="onlineAppShell"', template)
        app_js_match = re.search(r'/static/js/app\.js\?v=([^"\']+)', template)
        self.assertIsNotNone(app_js_match)
        app_js_version = app_js_match.group(1)
        if app_js_version.strip().startswith("{{"):
            self.assertIn("/static/js/app.js?v=", sw)
        else:
            self.assertIn(f"/static/js/app.js?v={app_js_version}", sw)
        self.assertIn("/static/js/modules/history.js", sw)
        self.assertIn("Приложение работает из кэша", offline)
        self.assertNotIn("cdn.tailwindcss.com", offline)


if __name__ == "__main__":
    unittest.main()

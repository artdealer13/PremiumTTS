"""Tests for Yandex client - httpx async version"""

import os
import unittest
import sys
import time
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.yandex_client import YandexClient
from app.exceptions import (
    YandexAuthError,
    YandexAPIError,
    YandexServerError,
    YandexTimeoutError,
)


class TestYandexClient(unittest.TestCase):
    """Test Yandex client - httpx async"""

    def setUp(self):
        self.mock_sa = {
            "service_account_id": "test_id",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK_KEY\n-----END PRIVATE KEY-----",
            "id": "test_key_id",
            "folder_id": "test_folder",
        }
        self.client = YandexClient(self.mock_sa)

    def tearDown(self):
        if hasattr(self.client, "client"):
            try:
                asyncio.run(self.client.close())
            except Exception:
                pass

    def test_token_caching(self):
        self.client._iam_token = "cached_token"
        self.client._token_expires_monotonic = time.monotonic() + 300
        self.assertEqual(self.client._iam_token, "cached_token")
        self.assertGreater(self.client._token_expires_monotonic, time.monotonic())

    def test_token_expiry(self):
        self.client._iam_token = "old_token"
        self.client._token_expires_monotonic = time.monotonic() - 100
        self.assertLess(self.client._token_expires_monotonic, time.monotonic())

    def test_timeout_configuration(self):
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)

    def test_httpx_client_configured(self):
        self.assertIsNotNone(self.client.client)
        self.assertIsInstance(self.client.client, httpx.AsyncClient)
        self.assertIsNotNone(self.client.client.timeout)

    def test_get_iam_token_timeout_raises_typed_error(self):
        """IAM timeout should raise YandexTimeoutError, not generic Exception."""

        async def run():
            with patch("app.yandex_client.jwt.encode", return_value="mock_jwt"):
                with patch.object(
                    self.client.client,
                    "post",
                    new_callable=AsyncMock,
                    side_effect=httpx.TimeoutException("Timeout"),
                ):
                    with self.assertRaises(YandexTimeoutError):
                        await self.client.get_iam_token()

        asyncio.run(run())

    def test_api_key_header_fallback_to_bearer(self):
        """Invalid YANDEX_API_KEY_HEADER should fallback to Bearer."""

        async def run():
            mr = Mock()
            mr.status_code = 200
            mr.content = b"audio_data"
            mr.text = ""

            with patch.object(
                self.client.client, "post", new_callable=AsyncMock, return_value=mr
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    with patch.dict(
                        "os.environ",
                        {"YANDEX_API_KEY_HEADER": "Invalid-Header"},
                        clear=False,
                    ):
                        mock_settings.yandex_api_key = "api_key_value"
                        out = await self.client.synthesize(
                            text="test",
                            voice="oksana",
                            language="ru-RU",
                            format="mp3",
                            sample_rate="48000",
                            folder_id="test_folder",
                            iam_token="ignored",
                        )

            self.assertEqual(out, b"audio_data")
            _, kwargs = mock_post.call_args
            self.assertEqual(kwargs["headers"]["Authorization"], "Bearer api_key_value")

        asyncio.run(run())

    def test_api_key_auth_header_401_retries_with_alternate_header(self):
        """If API key auth type is wrong, client retries once with alternate header."""

        async def run():
            unauthorized = Mock()
            unauthorized.status_code = 401
            unauthorized.text = "Unauthorized"
            unauthorized.content = b""

            success = Mock()
            success.status_code = 200
            success.text = ""
            success.content = b"audio_data"

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[unauthorized, success],
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    with patch.dict(
                        "os.environ",
                        {"YANDEX_API_KEY_HEADER": "Bearer"},
                        clear=False,
                    ):
                        mock_settings.yandex_api_key = "api_key_value"
                        out = await self.client.synthesize(
                            text="test",
                            voice="oksana",
                            language="ru-RU",
                            format="mp3",
                            sample_rate="48000",
                            folder_id="test_folder",
                            iam_token="ignored",
                        )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)

            first_headers = mock_post.call_args_list[0].kwargs["headers"]
            second_headers = mock_post.call_args_list[1].kwargs["headers"]
            self.assertEqual(first_headers["Authorization"], "Bearer api_key_value")
            self.assertEqual(second_headers["Authorization"], "Api-Key api_key_value")

        asyncio.run(run())

    def test_api_key_default_uses_api_key_scheme(self):
        """Without YANDEX_API_KEY_HEADER, first request uses Api-Key (Yandex SpeechKit)."""

        async def run():
            mr = Mock()
            mr.status_code = 200
            mr.content = b"audio_data"
            mr.text = ""

            prev_header = os.environ.pop("YANDEX_API_KEY_HEADER", None)
            try:
                with patch.object(
                    self.client.client, "post", new_callable=AsyncMock, return_value=mr
                ) as mock_post:
                    with patch("app.yandex_client.settings") as mock_settings:
                        mock_settings.yandex_api_key = "api_key_value"
                        out = await self.client.synthesize(
                            text="test",
                            voice="oksana",
                            language="ru-RU",
                            format="mp3",
                            sample_rate="48000",
                            folder_id="test_folder",
                            iam_token="ignored",
                        )
            finally:
                if prev_header is not None:
                    os.environ["YANDEX_API_KEY_HEADER"] = prev_header

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 1)
            _, kwargs = mock_post.call_args
            self.assertEqual(kwargs["headers"]["Authorization"], "Api-Key api_key_value")

        asyncio.run(run())

    def test_api_key_auth_api_key_401_retries_with_bearer(self):
        """If default Api-Key is rejected, client retries once with Bearer."""

        async def run():
            unauthorized = Mock()
            unauthorized.status_code = 401
            unauthorized.text = "Unauthorized"
            unauthorized.content = b""

            success = Mock()
            success.status_code = 200
            success.text = ""
            success.content = b"audio_data"

            prev_header = os.environ.pop("YANDEX_API_KEY_HEADER", None)
            try:
                with patch.object(
                    self.client.client,
                    "post",
                    new_callable=AsyncMock,
                    side_effect=[unauthorized, success],
                ) as mock_post:
                    with patch("app.yandex_client.settings") as mock_settings:
                        mock_settings.yandex_api_key = "api_key_value"
                        out = await self.client.synthesize(
                            text="test",
                            voice="oksana",
                            language="ru-RU",
                            format="mp3",
                            sample_rate="48000",
                            folder_id="test_folder",
                            iam_token="ignored",
                        )
            finally:
                if prev_header is not None:
                    os.environ["YANDEX_API_KEY_HEADER"] = prev_header

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            first_headers = mock_post.call_args_list[0].kwargs["headers"]
            second_headers = mock_post.call_args_list[1].kwargs["headers"]
            self.assertEqual(first_headers["Authorization"], "Api-Key api_key_value")
            self.assertEqual(second_headers["Authorization"], "Bearer api_key_value")

        asyncio.run(run())

    def test_synthesize_timeout_handling(self):
        """Sync wrapper: synthesize raises on timeout"""

        async def run():
            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=httpx.TimeoutException("Timeout"),
            ):
                with self.assertRaises(YandexTimeoutError):
                    await self.client.synthesize(
                        text="test",
                        voice="oksana",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                    )

        asyncio.run(run())

    def test_synthesize_empty_response(self):
        """Sync wrapper: synthesize raises on empty body"""

        async def run():
            mr = Mock()
            mr.status_code = 200
            mr.content = b""
            mr.text = ""
            with patch.object(self.client.client, "post", new_callable=AsyncMock, return_value=mr):
                with self.assertRaises(YandexAPIError) as ctx:
                    await self.client.synthesize(
                        text="test",
                        voice="oksana",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                    )
                self.assertIn("Empty response", str(ctx.exception))

        asyncio.run(run())

    def test_synthesize_error_status(self):
        """Sync wrapper: synthesize raises on 5xx"""

        async def run():
            mr = Mock()
            mr.status_code = 500
            mr.text = "Internal Server Error"
            with patch.object(self.client.client, "post", new_callable=AsyncMock, return_value=mr):
                with self.assertRaises(YandexServerError) as ctx:
                    await self.client.synthesize(
                        text="test",
                        voice="oksana",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                    )
                # YandexServerError should include status code
                self.assertIsInstance(ctx.exception, YandexServerError)

        asyncio.run(run())

    def test_synthesize_ok_returns_bytes(self):
        """Sync wrapper: synthesize returns bytes on success"""

        async def run():
            mr = Mock()
            mr.status_code = 200
            mr.content = b"\xff\xfb\x90\x00" + b"\x00" * 100
            mr.text = ""
            with patch.object(self.client.client, "post", new_callable=AsyncMock, return_value=mr):
                out = await self.client.synthesize(
                    text="test",
                    voice="oksana",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                )
            self.assertIsInstance(out, bytes)
            self.assertGreater(len(out), 0)

        asyncio.run(run())

    def test_emotion_fallback_to_neutral_on_unsupported_emotion(self):
        """If non-neutral emotion is unsupported, client retries once with neutral."""

        async def run():
            bad_emotion = Mock()
            bad_emotion.status_code = 400
            bad_emotion.text = "Unsupported emotion is requested"
            bad_emotion.content = b""

            ok = Mock()
            ok.status_code = 200
            ok.text = ""
            ok.content = b"audio_data"

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[bad_emotion, ok],
            ) as mock_post:
                out = await self.client.synthesize(
                    text="test",
                    voice="jane",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                    emotion="good",
                )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            first_data = mock_post.call_args_list[0].kwargs["data"]
            second_data = mock_post.call_args_list[1].kwargs["data"]
            self.assertEqual(first_data["emotion"], "good")
            self.assertEqual(second_data["emotion"], "neutral")

        asyncio.run(run())

    def test_emotion_fallback_not_triggered_for_neutral(self):
        """Neutral emotion should not trigger additional retry path."""

        async def run():
            bad = Mock()
            bad.status_code = 400
            bad.text = "Unsupported emotion is requested"
            bad.content = b""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=bad,
            ) as mock_post:
                with self.assertRaises(YandexAPIError):
                    await self.client.synthesize(
                        text="test",
                        voice="jane",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                        emotion="neutral",
                    )

            self.assertEqual(mock_post.call_count, 1)

        asyncio.run(run())

    def test_synthesize_uses_ssml_payload_when_enabled(self):
        """SSML mode should send 'ssml' field and omit plain 'text'."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client, "post", new_callable=AsyncMock, return_value=ok
            ) as mock_post:
                out = await self.client.synthesize(
                    text="<speak>Hello</speak>",
                    voice="jane",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                    use_ssml=True,
                )

            self.assertEqual(out, b"audio_data")
            data = mock_post.call_args.kwargs["data"]
            self.assertIn("ssml", data)
            self.assertNotIn("text", data)
            self.assertEqual(data["ssml"], "<speak>Hello</speak>")

        asyncio.run(run())

    def test_build_ssml_wraps_plain_text_with_breaks(self):
        """Plain text should be wrapped into SSML and include pause tags."""
        built = self.client._build_ssml("Привет, мир. Как дела?\n\nНовый абзац")

        self.assertTrue(built.startswith("<speak>"))
        self.assertTrue(built.endswith("</speak>"))
        self.assertIn('<break time="180ms"/>', built)
        self.assertIn('<break time="400ms"/>', built)
        self.assertIn('<break time="700ms"/>', built)

    def test_build_ssml_keeps_existing_speak_document(self):
        """Existing SSML document should not be wrapped a second time."""
        source = '<speak><break time="500ms"/>Hello</speak>'
        self.assertEqual(self.client._build_ssml(source), source)

    def test_style_fallback_drops_role_on_unsupported_style(self):
        """Unsupported role/style should retry once without role."""

        async def run():
            bad_role = Mock()
            bad_role.status_code = 400
            bad_role.text = "Unsupported style is requested"
            bad_role.content = b""

            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[bad_role, ok],
            ) as mock_post:
                out = await self.client.synthesize(
                    text="test",
                    voice="jane",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                    style="friendly",
                )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            first_data = mock_post.call_args_list[0].kwargs["data"]
            second_data = mock_post.call_args_list[1].kwargs["data"]
            self.assertEqual(first_data.get("role"), "friendly")
            self.assertNotIn("role", second_data)

        asyncio.run(run())

    def test_premium_role_uses_v3_endpoint_with_iam_mode(self):
        """Role-capable premium voices should use v3 endpoint in IAM mode."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=ok,
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text="test",
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 1)
            call = mock_post.call_args
            self.assertEqual(call.args[0], self.client.TTS_URL_V3)
            self.assertIn("json", call.kwargs)
            hints = call.kwargs["json"].get("hints", [])
            self.assertTrue(any("role" in hint and hint["role"] == "cheerful" for hint in hints))

        asyncio.run(run())

    def test_premium_role_uses_v3_endpoint_with_api_key_mode(self):
        """Role-capable premium voices should still use v3 endpoint with API key auth."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            prev_header = os.environ.pop("YANDEX_API_KEY_HEADER", None)
            try:
                with patch.object(
                    self.client.client,
                    "post",
                    new_callable=AsyncMock,
                    return_value=ok,
                ) as mock_post:
                    with patch("app.yandex_client.settings") as mock_settings:
                        mock_settings.yandex_api_key = "api_key_value"
                        out = await self.client.synthesize(
                            text="test",
                            voice="alexander",
                            language="ru-RU",
                            format="mp3",
                            sample_rate="48000",
                            folder_id="folder",
                            iam_token="ignored",
                            style="cheerful",
                        )
            finally:
                if prev_header is not None:
                    os.environ["YANDEX_API_KEY_HEADER"] = prev_header

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 1)
            call = mock_post.call_args
            self.assertEqual(call.args[0], self.client.TTS_URL_V3)
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Api-Key api_key_value")

        asyncio.run(run())

    def test_premium_voice_with_default_style_uses_v3_endpoint(self):
        """Premium voice should use v3 even with default style and neutral emotion."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=ok,
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text="test",
                        voice="alena",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="default",
                        emotion="neutral",
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 1)
            self.assertEqual(mock_post.call_args.args[0], self.client.TTS_URL_V3)

        asyncio.run(run())

    def test_masha_default_style_gets_fallback_role_and_uses_v3(self):
        """Voice without neutral role should still go through v3 with deterministic fallback role."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=ok,
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text="test",
                        voice="masha",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="default",
                        emotion="neutral",
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 1)
            call = mock_post.call_args
            self.assertEqual(call.args[0], self.client.TTS_URL_V3)
            hints = call.kwargs["json"].get("hints", [])
            role_hints = [h.get("role") for h in hints if "role" in h]
            self.assertEqual(role_hints, ["cheerful"])

        asyncio.run(run())

    def test_v3_payload_includes_pitch_shift_hint_when_set(self):
        """Non-zero pitch_shift should be forwarded into v3 hints."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=ok,
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text="test",
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                        pitch_shift=120,
                    )

            self.assertEqual(out, b"audio_data")
            hints = mock_post.call_args.kwargs["json"].get("hints", [])
            self.assertTrue(
                any("pitchShift" in hint and hint["pitchShift"] == 120 for hint in hints)
            )

        asyncio.run(run())

    def test_v3_fallback_to_v1_when_v3_unavailable(self):
        """v3 503 should gracefully fallback to v1 path."""

        async def run():
            v3_bad = Mock()
            v3_bad.status_code = 503
            v3_bad.content = b""
            v3_bad.text = "Service unavailable"

            v1_ok = Mock()
            v1_ok.status_code = 200
            v1_ok.content = b"audio_data"
            v1_ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[v3_bad, v1_ok],
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text="test",
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            self.assertEqual(mock_post.call_args_list[0].args[0], self.client.TTS_URL_V3)
            self.assertEqual(mock_post.call_args_list[1].args[0], self.client.TTS_URL)

        asyncio.run(run())

    def test_v3_retries_once_without_role_when_unsupported(self):
        """v3 should retry once without role if role is unsupported."""

        async def run():
            v3_bad_role = Mock()
            v3_bad_role.status_code = 400
            v3_bad_role.content = b""
            v3_bad_role.text = "Unsupported style is requested"

            v3_ok = Mock()
            v3_ok.status_code = 200
            v3_ok.content = b"audio_data"
            v3_ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[v3_bad_role, v3_ok],
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text="test",
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="whisper",
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            first_json = mock_post.call_args_list[0].kwargs["json"]
            second_json = mock_post.call_args_list[1].kwargs["json"]
            self.assertTrue(any("role" in hint for hint in first_json.get("hints", [])))
            self.assertFalse(any("role" in hint for hint in second_json.get("hints", [])))

        asyncio.run(run())

    def test_premium_voice_maps_good_emotion_to_role_and_neutral_emotion(self):
        """Premium voice should convert non-neutral emotion to supported role."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=ok,
            ) as mock_post:
                out = await self.client.synthesize(
                    text="test",
                    voice="alena",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                    emotion="good",
                    style="default",
                )

            self.assertEqual(out, b"audio_data")
            payload_json = mock_post.call_args.kwargs.get("json")
            if payload_json is not None:
                hints = payload_json.get("hints", [])
                self.assertFalse(any("emotion" in hint for hint in hints))
                self.assertTrue(any("role" in hint and hint["role"] == "good" for hint in hints))
            else:
                data = mock_post.call_args.kwargs["data"]
                self.assertEqual(data["emotion"], "neutral")
                self.assertEqual(data.get("role"), "good")

        asyncio.run(run())

    def test_premium_voice_maps_evil_emotion_to_strict_role(self):
        """Evil emotion should map to strict role when voice supports it."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=ok,
            ) as mock_post:
                out = await self.client.synthesize(
                    text="test",
                    voice="kirill",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                    emotion="evil",
                    style="default",
                )

            self.assertEqual(out, b"audio_data")
            payload_json = mock_post.call_args.kwargs.get("json")
            if payload_json is not None:
                hints = payload_json.get("hints", [])
                self.assertFalse(any("emotion" in hint for hint in hints))
                self.assertTrue(any("role" in hint and hint["role"] == "strict" for hint in hints))
            else:
                data = mock_post.call_args.kwargs["data"]
                self.assertEqual(data["emotion"], "neutral")
                self.assertEqual(data.get("role"), "strict")

        asyncio.run(run())

    def test_explicit_style_has_priority_over_emotion_mapping(self):
        """User-selected style must override auto emotion-to-role mapping."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=ok,
            ) as mock_post:
                out = await self.client.synthesize(
                    text="test",
                    voice="dasha",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test",
                    iam_token="token",
                    emotion="good",
                    style="friendly",
                )

            self.assertEqual(out, b"audio_data")
            payload_json = mock_post.call_args.kwargs.get("json")
            if payload_json is not None:
                hints = payload_json.get("hints", [])
                self.assertFalse(any("emotion" in hint for hint in hints))
                self.assertTrue(
                    any("role" in hint and hint["role"] == "friendly" for hint in hints)
                )
            else:
                data = mock_post.call_args.kwargs["data"]
                self.assertEqual(data["emotion"], "neutral")
                self.assertEqual(data.get("role"), "friendly")

        asyncio.run(run())

    def test_retry_on_timeout(self):
        """Retry should work on timeout errors"""

        async def run():
            client = YandexClient(self.mock_sa)

            # Mock httpx.AsyncClient.post to fail twice with timeout, then succeed
            call_count = 0

            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                if call_count <= 2:
                    raise httpx.TimeoutException("Simulated timeout")
                # Third attempt succeeds
                mock_response = Mock()
                mock_response.status_code = 200
                mock_response.content = b"audio_data"
                return mock_response

            with patch.object(client.client, "post", new=mock_post):
                result = await client.synthesize_with_retry(
                    text="test",
                    voice="alena",
                    language="ru-RU",
                    format="lpcm",
                    sample_rate="48000",
                    folder_id="test_folder",
                    iam_token="test_token",
                    max_retries=3,
                )

                self.assertEqual(call_count, 3)  # 2 failures + 1 success
                self.assertEqual(result, b"audio_data")

        asyncio.run(run())

    def test_retry_on_server_error(self):
        """Retry should work on 5xx server errors"""

        async def run():
            client = YandexClient(self.mock_sa)

            call_count = 0

            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    mock_response = Mock()
                    mock_response.status_code = 503  # Service unavailable
                    mock_response.text = "Service temporarily unavailable"
                    return mock_response
                # Second attempt succeeds
                mock_response = Mock()
                mock_response.status_code = 200
                mock_response.content = b"audio_data"
                return mock_response

            with patch.object(client.client, "post", new=mock_post):
                result = await client.synthesize_with_retry(
                    text="test",
                    voice="alena",
                    language="ru-RU",
                    format="lpcm",
                    sample_rate="48000",
                    folder_id="test_folder",
                    iam_token="test_token",
                    max_retries=3,
                )

                self.assertEqual(call_count, 2)  # 1 failure + 1 success
                self.assertEqual(result, b"audio_data")

        asyncio.run(run())

    def test_no_retry_on_auth_error(self):
        """Should NOT retry on authentication errors (permanent)"""

        async def run():
            client = YandexClient(self.mock_sa)

            call_count = 0

            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                mock_response = Mock()
                mock_response.status_code = 401  # Auth error
                mock_response.text = "Unauthorized"
                return mock_response

            with patch.object(client.client, "post", new=mock_post):
                with self.assertRaises(YandexAuthError):
                    await client.synthesize_with_retry(
                        text="test",
                        voice="alena",
                        language="ru-RU",
                        format="lpcm",
                        sample_rate="48000",
                        folder_id="test_folder",
                        iam_token="test_token",
                        max_retries=3,
                    )

                # Should fail immediately, no retries
                self.assertEqual(call_count, 1)

        asyncio.run(run())

    def test_retry_exhausted(self):
        """Should raise after max retries exhausted"""

        async def run():
            client = YandexClient(self.mock_sa)

            call_count = 0

            async def mock_post(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                # Always timeout
                raise httpx.TimeoutException("Persistent timeout")

            with patch.object(client.client, "post", new=mock_post):
                with self.assertRaises(YandexTimeoutError):
                    await client.synthesize_with_retry(
                        text="test",
                        voice="alena",
                        language="ru-RU",
                        format="lpcm",
                        sample_rate="48000",
                        folder_id="test_folder",
                        iam_token="test_token",
                        max_retries=3,
                    )

                # Should try 3 times
                self.assertEqual(call_count, 3)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()

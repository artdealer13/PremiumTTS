"""Tests for Yandex client - httpx async version"""

import os
import unittest
import sys
import time
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock, MagicMock
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.yandex_client import (
    _SimpleCircuitBreaker,
    AdvancedSSMLBuilder,
    YandexClient,
    YandexRetryPolicy,
    resolve_adaptive_segment_params,
)
from app.tts_providers import YandexProvider
from app.exceptions import (
    YandexAuthError,
    YandexAPIError,
    YandexRateLimitError,
    YandexServerError,
    YandexTimeoutError,
)
from app.constants import TTSReasonCode


class TestYandexClient(unittest.TestCase):
    """Test Yandex client - httpx async"""

    def setUp(self):
        self._test_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._test_loop)
        self.mock_sa = {
            "service_account_id": "test_id",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK_KEY\n-----END PRIVATE KEY-----",
            "id": "test_key_id",
            "folder_id": "test_folder",
        }
        self.client = YandexClient(self.mock_sa)
        self.provider = YandexProvider(self.mock_sa)

    def tearDown(self):
        for active_client in (getattr(self, "client", None), getattr(self, "provider", None)):
            if active_client is None:
                continue
            if hasattr(active_client, "client"):
                try:
                    self._test_loop.run_until_complete(active_client.close())
                except Exception:
                    pass
        if hasattr(self, "_test_loop"):
            try:
                self._test_loop.close()
            except Exception:
                pass
            asyncio.set_event_loop(None)

    def test_provider_exposes_yandex_client_ssml_builder(self):
        built = self.provider._build_ssml("Привет, мир. Как дела?")

        self.assertTrue(built.startswith("<speak>"))
        self.assertIn("<prosody", built)

    def test_provider_uses_client_quality_profile(self):
        with patch("app.yandex_client.settings") as mock_settings:
            mock_settings.YANDEX_ENHANCED_NATURALNESS = True
            mock_settings.ultra_intensity = "medium"
            resolved = self.provider._resolve_quality_profile(
                text="Привет! Как дела?",
                voice="marina",
                style="default",
                speed="1.0",
                pitch_shift=0,
            )

        self.assertEqual(resolved[2], "friendly")
        self.assertEqual(resolved[3], False)

    def test_provider_pitch_jitter_delegates_to_client(self):
        with patch("app.yandex_client.settings") as mock_settings:
            mock_settings.YANDEX_ENHANCED_NATURALNESS = True
            mock_settings.ultra_intensity = "medium"
            jittered = self.provider._apply_naturalness_pitch_jitter(
                text="".join(["слово "] * 20),
                pitch_shift=10,
            )

        self.assertIsInstance(jittered, int)
        self.assertGreaterEqual(jittered, -220)
        self.assertLessEqual(jittered, 220)

    def test_provider_get_iam_token_delegates(self):
        async def run():
            with patch.object(
                self.provider.client, "get_iam_token", new_callable=AsyncMock, return_value="token"
            ):
                token = await self.provider.get_iam_token()
            self.assertEqual(token, "token")

        asyncio.run(run())

    def test_provider_retry_delegates_when_yandex_client_symbol_is_not_type(self):
        """Regression guard: monkeypatched YandexClient symbol must not break isinstance checks."""

        async def run():
            delegated_client = MagicMock()
            delegated_client.synthesize_with_retry = AsyncMock(return_value=b"delegated")
            self.provider.client = delegated_client

            with patch("app.tts_providers.yandex.yandex_client_module.YandexClient", new=Mock()):
                out = await self.provider.synthesize_with_retry(
                    text="test",
                    voice="marina",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="folder",
                    iam_token="token",
                )

            self.assertEqual(out, b"delegated")
            delegated_client.synthesize_with_retry.assert_awaited_once()

        asyncio.run(run())

    def test_provider_synthesize_robust_blocks_when_breaker_is_open(self):
        """Regression guard: open breaker should hard-block robust synthesis path."""

        async def run():
            self.provider._breaker.allow_request = Mock(return_value=False)
            with self.assertRaises(YandexAPIError):
                await self.provider.synthesize_robust(
                    text="blocked",
                    voice="marina",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="folder",
                    iam_token="token",
                )

        asyncio.run(run())

    def test_provider_synthesize_with_retry_concrete_client_retries_and_updates_breaker(self):
        """Provider retry path should retry transient errors and update breaker state."""

        async def run():
            self.provider.synthesize = AsyncMock(
                side_effect=[httpx.ReadTimeout("boom"), b"ok-audio"]
            )
            self.provider._retry_policy.is_retryable_exception = Mock(return_value=True)
            self.provider._retry_policy.compute_backoff_seconds = Mock(return_value=0.0)
            self.provider._breaker.record_failure = Mock()
            self.provider._breaker.record_success = Mock()

            with patch(
                "app.tts_providers.yandex.asyncio.sleep", new_callable=AsyncMock
            ) as sleep_mock:
                out = await self.provider.synthesize_with_retry(
                    text="retry",
                    voice="marina",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="folder",
                    iam_token="token",
                    max_transport_retries=2,
                )

            self.assertEqual(out, b"ok-audio")
            self.assertEqual(self.provider.synthesize.await_count, 2)
            self.provider._breaker.record_failure.assert_called_once()
            self.provider._breaker.record_success.assert_called_once()
            sleep_mock.assert_awaited_once()

        asyncio.run(run())

    def test_provider_build_ssml_uses_soft_naturalness_tuning_when_enabled(self):
        """Naturalness toggle should force soft intensity and apply post-build tuning."""

        with patch("app.tts_providers.yandex.yandex_client_module.settings") as mock_settings:
            mock_settings.YANDEX_ENHANCED_NATURALNESS = True
            mock_settings.ultra_intensity = "max"

            self.provider._ssml_builder.build = Mock(return_value="<speak>raw</speak>")
            self.provider._apply_naturalness_ssml_tuning = Mock(return_value="<speak>tuned</speak>")

            result = self.provider._build_ssml("Привет мир")

        self.assertEqual(result, "<speak>tuned</speak>")
        self.provider._ssml_builder.build.assert_called_once_with(
            "Привет мир", mode="narrative", intensity="soft"
        )
        self.provider._apply_naturalness_ssml_tuning.assert_called_once()

    def test_get_iam_token_returns_cached_value_without_second_http_call(self):
        """IAM cache guard: second get_iam_token call should reuse cached token."""

        async def run():
            ok = Mock()
            ok.status_code = 200
            ok.text = ""
            ok.json = Mock(return_value={"iamToken": "cached-iam"})
            ok.raise_for_status = Mock(return_value=None)

            with patch("app.yandex_client.jwt.encode", return_value="mock-jwt"):
                with patch.object(
                    self.client.client,
                    "post",
                    new_callable=AsyncMock,
                    return_value=ok,
                ) as post_mock:
                    first = await self.client.get_iam_token()
                    second = await self.client.get_iam_token()

            self.assertEqual(first, "cached-iam")
            self.assertEqual(second, "cached-iam")
            self.assertEqual(post_mock.await_count, 1)

        asyncio.run(run())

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

    def test_voice_alias_canonicalization_maps_oksana_to_marina(self):
        self.assertEqual(
            self.client._canonicalize_voice_for_language("oksana", "ru-RU"),
            "marina",
        )

    def test_voice_alias_canonicalization_maps_legacy_aliases_to_stable_voices(self):
        self.assertEqual(self.client._canonicalize_voice_for_language("alyss", "ru-RU"), "marina")
        self.assertEqual(
            self.client._canonicalize_voice_for_language("ermil", "ru-RU"), "alexander"
        )
        self.assertEqual(self.client._canonicalize_voice_for_language("jane", "en-US"), "jane")

    def test_voice_rejected_fallback_is_allowed_without_quality_degradation(self):
        self.assertTrue(
            self.client._is_fallback_allowed(
                TTSReasonCode.VOICE_REJECTED,
                category="quality",
                allow_quality_degradation=False,
                request_id="req",
                session_id="sess",
            )
        )

    def test_retry_policy_marks_transport_errors_retryable(self):
        policy = YandexRetryPolicy()

        self.assertTrue(policy.is_retryable_exception(httpx.ReadTimeout("read timeout")))
        self.assertTrue(policy.is_retryable_exception(httpx.ConnectTimeout("connect timeout")))
        self.assertTrue(policy.is_retryable_exception(httpx.ReadError("peer closed connection")))
        self.assertTrue(
            policy.is_retryable_exception(Exception("incomplete chunked read while reading body"))
        )

    def test_retry_policy_does_not_retry_auth_like_errors(self):
        policy = YandexRetryPolicy()
        self.assertFalse(policy.is_retryable_exception(YandexAuthError()))

    def test_retry_policy_retries_rate_limit_errors(self):
        policy = YandexRetryPolicy()
        self.assertTrue(policy.is_retryable_exception(YandexRateLimitError()))

    def test_retry_policy_backoff_has_jitter(self):
        policy = YandexRetryPolicy(max_attempts=3, base_backoff_seconds=0.4, jitter_max_ms=500)

        class _State:
            def __init__(self, attempt_number):
                self.attempt_number = attempt_number

        d1 = policy.compute_backoff_seconds(_State(1))
        d2 = policy.compute_backoff_seconds(_State(2))
        d3 = policy.compute_backoff_seconds(_State(3))

        self.assertGreaterEqual(d1, 0.4)
        self.assertLessEqual(d1, 0.9)
        self.assertGreaterEqual(d2, 0.8)
        self.assertLessEqual(d2, 1.3)
        self.assertGreaterEqual(d3, 1.6)
        self.assertLessEqual(d3, 2.1)

    def test_circuit_breaker_logs_open_and_close_transitions(self):
        with (
            patch("app.yandex_client.logger.error") as log_error,
            patch("app.yandex_client.logger.info") as log_info,
        ):
            breaker = _SimpleCircuitBreaker(failure_threshold=2, recovery_timeout_seconds=120)
            breaker.record_failure()
            breaker.record_failure()
            breaker.record_success()

        self.assertTrue(log_error.called)
        self.assertTrue(log_info.called)

    def test_client_synthesize_with_retry_retries_rate_limit_once(self):
        async def run():
            self.client.synthesize = AsyncMock(side_effect=[YandexRateLimitError(), b"retry-ok"])

            with patch("app.yandex_client.asyncio.sleep", new_callable=AsyncMock) as sleep_mock:
                result = await self.client.synthesize_with_retry(
                    text="retry",
                    voice="marina",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="folder",
                    iam_token="token",
                    max_retries=2,
                )

            self.assertEqual(result, b"retry-ok")
            self.assertEqual(self.client.synthesize.await_count, 2)
            self.assertGreaterEqual(sleep_mock.await_count, 1)

        asyncio.run(run())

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
                            voice="jane",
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
                            voice="jane",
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
                            voice="jane",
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
                            voice="jane",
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
                        voice="marina",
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
                        voice="marina",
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
                        voice="marina",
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
                    voice="marina",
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
            payload = mock_post.call_args.kwargs["data"]
            self.assertIn("ssml", payload)
            self.assertNotIn("text", payload)
            self.assertEqual(payload["ssml"], "<speak>Hello</speak>")

        asyncio.run(run())

    def test_build_ssml_wraps_plain_text_with_breaks(self):
        """Plain text should be wrapped into SSML and include expressive prosody."""
        built = self.client._build_ssml("Привет, мир. Как дела?\n\nНовый абзац")

        self.assertTrue(built.startswith("<speak>"))
        self.assertTrue(built.endswith("</speak>"))
        self.assertIn("<prosody", built)
        self.assertIn('rate="104%"', built)
        self.assertIn('pitch="+3st"', built)
        self.assertIn('<break time="170ms"/>', built)
        self.assertIn('<break time="320ms"/>', built)
        self.assertIn('<break time="300ms"/>', built)

    def test_build_ssml_keeps_existing_speak_document(self):
        """Existing SSML document should not be wrapped a second time."""
        source = '<speak><break time="500ms"/>Hello</speak>'
        self.assertEqual(self.client._build_ssml(source), source)

    def test_build_ssml_uses_soft_profile_when_naturalness_enabled(self):
        """Naturalness toggle should enforce lighter SSML profile by default."""
        with patch("app.yandex_client.settings") as mock_settings:
            mock_settings.YANDEX_ENHANCED_NATURALNESS = True
            mock_settings.ultra_intensity = "medium"
            ssml = self.client._build_ssml("Привет! Как дела?")

        self.assertIn('rate="104%"', ssml)
        self.assertIn('pitch="+3st"', ssml)
        self.assertIn('<break time="320ms"/>', ssml)

    def test_build_ssml_applies_light_prosody_for_long_sentence(self):
        """Long sentences should be tuned with lighter prosody when naturalness is enabled."""
        long_sentence = (
            "Это очень длинное предложение которое специально содержит больше пятнадцати слов "
            "чтобы проверить мягкую просодию и заметную паузу в триста миллисекунд."
        )
        with patch("app.yandex_client.settings") as mock_settings:
            mock_settings.YANDEX_ENHANCED_NATURALNESS = True
            mock_settings.ultra_intensity = "medium"
            ssml = self.client._build_ssml(long_sentence)

        self.assertIn('rate="102%"', ssml)
        self.assertIn('pitch="+2st"', ssml)
        self.assertNotIn('<break time="300ms"/>', ssml)

    def test_build_legacy_ssml_strips_advanced_tags(self):
        source = (
            '<speak><p><prosody rate="95%">Привет '
            '<emphasis level="strong">мир</emphasis></prosody></p></speak>'
        )
        built = self.client._build_legacy_ssml(source)

        self.assertNotIn("<prosody", built)
        self.assertNotIn("<emphasis", built)
        self.assertNotIn("<p>", built)
        self.assertIn("<speak>", built)

    def test_advanced_ssml_builder_adds_strong_emphasis_for_keywords(self):
        builder = AdvancedSSMLBuilder(keywords={"критично"})
        ssml = builder.build("Это критично важно для запуска.", mode="narrative")

        self.assertIn('<emphasis level="strong">критично</emphasis>', ssml.lower())

    def test_advanced_ssml_builder_dialog_mode_uses_question_contour(self):
        builder = AdvancedSSMLBuilder()
        ssml = builder.build("Готовы ли мы к релизу?", mode="dialog")

        self.assertIn('contour="(0%,+0st) (60%,+2st) (100%,+4st)"', ssml)
        self.assertIn('rate="110%"', ssml)

    def test_advanced_ssml_builder_strengthens_mixed_text(self):
        builder = AdvancedSSMLBuilder()
        ssml = builder.build("Привет, world!", mode="dialog")

        self.assertIn('rate="109%"', ssml)
        self.assertIn('pitch="+5st"', ssml)

    def test_advanced_ssml_builder_adds_breathing_pause_for_cues(self):
        builder = AdvancedSSMLBuilder()
        ssml = builder.build("Мы готовы. Но важно ускориться!", mode="dialog")

        self.assertIn('<break time="220ms"/>', ssml)

    def test_advanced_ssml_builder_emphasizes_names(self):
        builder = AdvancedSSMLBuilder()
        ssml = builder.build("Марина рассказывает историю очень эмоционально.", mode="narrative")

        self.assertIn('<emphasis level="moderate">Марина</emphasis>', ssml)

    def test_advanced_ssml_builder_intensity_levels_change_expression(self):
        builder = AdvancedSSMLBuilder()
        source = "Мы готовы. Но это невероятно важно!"

        soft = builder.build(source, mode="dialog", intensity="soft")
        medium = builder.build(source, mode="dialog", intensity="medium")
        maximum = builder.build(source, mode="dialog", intensity="max")

        self.assertIn('rate="106%"', soft)
        self.assertIn('<emphasis level="moderate">невероятно</emphasis>', soft.lower())
        self.assertNotIn('break time="220ms"', soft)

        self.assertIn('rate="112%"', medium)
        self.assertIn('break time="220ms"', medium)

        self.assertIn('rate="116%"', maximum)
        self.assertIn('break time="280ms"', maximum)

    def test_adaptive_segment_params_vary_by_mode_and_role(self):
        short_dialog = resolve_adaptive_segment_params(
            text="— Привет, как дела?",
            base_speed="1.0",
            base_pitch_shift=0,
            role="friendly",
        )
        long_narrative = resolve_adaptive_segment_params(
            text=(
                "Это длинный повествовательный фрагмент без вопросов и без диалоговых маркеров, "
                "который должен звучать спокойнее и чуть медленнее для естественного восприятия. "
                "Он специально растянут, чтобы проверить замедление на длинных абзацах. "
                "Дополнительная фраза делает текст ещё длиннее, чтобы гарантированно попасть "
                "в самый медленный диапазон адаптивной скорости."
            ),
            base_speed="1.0",
            base_pitch_shift=0,
            role="neutral",
        )

        self.assertEqual(short_dialog[2], "dialog")
        self.assertEqual(short_dialog[0], "1.10")
        self.assertEqual(short_dialog[1], 12)

        self.assertEqual(long_narrative[2], "narrative")
        self.assertEqual(long_narrative[0], "0.92")
        self.assertEqual(long_narrative[1], -2)

    def test_infer_ssml_mode_prefers_dialog_for_expressive_text(self):
        mode = self.client._infer_ssml_mode('— Ты готов? "Да!"')
        self.assertEqual(mode, "dialog")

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

    def test_quality_fallback_blocked_raises_on_role_reject(self):
        """When quality degradation is disabled, role reject should fail fast."""

        async def run():
            bad_role = Mock()
            bad_role.status_code = 400
            bad_role.text = "Unsupported style is requested"
            bad_role.content = b""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=bad_role,
            ):
                with self.assertRaises(YandexAPIError) as ctx:
                    await self.client.synthesize(
                        text="test",
                        voice="jane",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                        style="friendly",
                        allow_quality_degradation=False,
                    )
            self.assertIn("TTS API error: 400", str(ctx.exception))

        asyncio.run(run())

    def test_pop_degradation_reasons_collects_codes(self):
        self.client._record_degradation_reason(
            "req-deg-1",
            TTSReasonCode.ROLE_REJECT,
            "quality",
            "sess-deg-1",
            "test reason",
        )
        self.client._record_degradation_reason(
            "req-deg-1",
            TTSReasonCode.TEXT_TOO_LONG,
            "quality",
            "sess-deg-1",
            "test reason",
        )

        reasons = self.client.pop_degradation_reasons("req-deg-1")
        self.assertEqual(reasons, ["ROLE_REJECT", "TEXT_TOO_LONG"])
        self.assertEqual(self.client.pop_degradation_reasons("req-deg-1"), [])

    def test_resolve_fallback_policy_with_all_keyword(self):
        policy = self.client._resolve_fallback_policy("all")
        self.assertTrue(all(policy.values()))

    def test_resolve_fallback_policy_supports_deny_tokens(self):
        policy = self.client._resolve_fallback_policy("all,-EMPTY_UTTERANCE,-VOICE_REJECTED")

        self.assertFalse(policy[TTSReasonCode.EMPTY_UTTERANCE])
        self.assertFalse(policy[TTSReasonCode.VOICE_REJECTED])
        self.assertTrue(policy[TTSReasonCode.ROLE_REJECT])

    def test_fallback_allowed_returns_false_when_policy_blocks_reason(self):
        self.client._fallback_policy = self.client._resolve_fallback_policy("all,-EMPTY_UTTERANCE")

        is_allowed = self.client._is_fallback_allowed(
            TTSReasonCode.EMPTY_UTTERANCE,
            category="quality",
            allow_quality_degradation=True,
            request_id="req-policy-1",
            session_id="sess-policy-1",
        )

        self.assertFalse(is_allowed)

    def test_fallback_allowed_respects_allow_quality_degradation_flag(self):
        self.client._fallback_policy = self.client._resolve_fallback_policy("all")

        is_allowed = self.client._is_fallback_allowed(
            TTSReasonCode.ROLE_REJECT,
            category="quality",
            allow_quality_degradation=False,
            request_id="req-policy-2",
            session_id="sess-policy-2",
        )

        # ROLE_REJECT is treated as availability fallback in current policy.
        self.assertTrue(is_allowed)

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

    def test_v3_request_uses_lufs_and_volume_hint_when_toggles_enabled(self):
        """v3 body should use LUFS and include volume hint when feature toggles are enabled."""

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
                    mock_settings.YANDEX_LUFS_NORMALIZATION = True
                    mock_settings.YANDEX_USE_VOLUME_HINT = True

                    out = await self.client.synthesize(
                        text="test",
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                        volume=3.0,
                    )

            self.assertEqual(out, b"audio_data")
            body = mock_post.call_args.kwargs["json"]
            self.assertEqual(body["loudnessNormalizationType"], "LUFS")
            hints = body.get("hints", [])
            self.assertTrue(any(h.get("volume") == 3.0 for h in hints if isinstance(h, dict)))

        asyncio.run(run())

    def test_v3_request_uses_max_peak_and_omits_volume_hint_when_disabled(self):
        """v3 body should fallback to MAX_PEAK and skip volume hint when toggles are disabled."""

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
                    mock_settings.YANDEX_LUFS_NORMALIZATION = False
                    mock_settings.YANDEX_USE_VOLUME_HINT = False

                    out = await self.client.synthesize(
                        text="test",
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                        volume=3.0,
                    )

            self.assertEqual(out, b"audio_data")
            body = mock_post.call_args.kwargs["json"]
            self.assertEqual(body["loudnessNormalizationType"], "MAX_PEAK")
            hints = body.get("hints", [])
            self.assertFalse(any("volume" in h for h in hints if isinstance(h, dict)))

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

    def test_marina_default_style_selects_profile_role_and_uses_v3(self):
        """Default style should use deterministic profile role for curated premium voice."""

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
                        voice="marina",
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
            self.assertIn(role_hints[0], {"friendly", "neutral", "whisper"})

        asyncio.run(run())

    def test_default_style_prefers_expressive_role_when_naturalness_enabled(self):
        """Naturalness toggle should prioritize expressive role over neutral for default style."""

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
                    mock_settings.YANDEX_ENHANCED_NATURALNESS = True
                    mock_settings.YANDEX_LUFS_NORMALIZATION = True
                    mock_settings.YANDEX_USE_VOLUME_HINT = True
                    mock_settings.ultra_intensity = "medium"

                    out = await self.client.synthesize(
                        text="Это тестовый текст для проверки выразительной роли.",
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="default",
                    )

            self.assertEqual(out, b"audio_data")
            hints = mock_post.call_args.kwargs["json"].get("hints", [])
            role_hints = [h.get("role") for h in hints if "role" in h]
            self.assertTrue(role_hints)
            self.assertEqual(role_hints[0], "cheerful")

        asyncio.run(run())

    def test_long_text_pitch_jitter_applied_when_naturalness_enabled(self):
        """Naturalness toggle should add small random pitch jitter for long texts."""
        long_text = "Один два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать тринадцать четырнадцать пятнадцать шестнадцать"
        with patch("app.yandex_client.settings") as mock_settings:
            mock_settings.YANDEX_ENHANCED_NATURALNESS = True
            with patch("app.yandex_client.random.randint", return_value=7):
                with patch("app.yandex_client.random.choice", return_value=True):
                    jittered = self.client._apply_naturalness_pitch_jitter(
                        text=long_text,
                        pitch_shift=20,
                    )

        self.assertEqual(jittered, 13)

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
                any("pitchShift" in hint and int(hint["pitchShift"]) >= 120 for hint in hints)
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

    def test_v3_fallback_to_v1_when_v3_returns_empty_utterance_400(self):
        """v3 Empty Utterance should retry in v3 once, then fallback to v1 if still failing."""

        async def run():
            v3_bad = Mock()
            v3_bad.status_code = 400
            v3_bad.content = b""
            v3_bad.text = (
                '{"error":{"grpcCode":3,"httpCode":400,"message":"Empty \'Utterance\' argument"}}'
            )

            v1_ok = Mock()
            v1_ok.status_code = 200
            v1_ok.content = b"audio_data"
            v1_ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[v3_bad, v3_bad, v1_ok],
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text='"К Аргументы"',
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                        use_ssml=True,
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 3)
            self.assertEqual(mock_post.call_args_list[0].args[0], self.client.TTS_URL_V3)
            self.assertEqual(mock_post.call_args_list[1].args[0], self.client.TTS_URL_V3)
            self.assertEqual(mock_post.call_args_list[2].args[0], self.client.TTS_URL)

        asyncio.run(run())

    def test_v3_retries_with_plain_text_when_ssml_hits_empty_utterance(self):
        """v3 should retry once with plain text when SSML payload is rejected as Empty Utterance."""

        async def run():
            v3_bad = Mock()
            v3_bad.status_code = 400
            v3_bad.content = b""
            v3_bad.text = (
                '{"error":{"grpcCode":3,"httpCode":400,"message":"Empty \'Utterance\' argument"}}'
            )

            v3_ok = Mock()
            v3_ok.status_code = 200
            v3_ok.content = b"audio_data"
            v3_ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[v3_bad, v3_ok],
            ) as mock_post:
                with patch("app.yandex_client.settings") as mock_settings:
                    mock_settings.yandex_api_key = ""
                    out = await self.client.synthesize(
                        text='"К Аргументы"',
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                        use_ssml=True,
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            self.assertEqual(mock_post.call_args_list[0].args[0], self.client.TTS_URL_V3)
            self.assertEqual(mock_post.call_args_list[1].args[0], self.client.TTS_URL_V3)

            first_json = mock_post.call_args_list[0].kwargs["json"]
            second_json = mock_post.call_args_list[1].kwargs["json"]
            self.assertIn("ssml", first_json)
            self.assertNotIn("text", first_json)
            self.assertIn("text", second_json)
            self.assertNotIn("ssml", second_json)

        asyncio.run(run())

    def test_v3_fallback_to_v1_when_v3_rejects_too_long_text(self):
        """v3 Too long text validation error should fallback to v1 path."""

        async def run():
            v3_bad = Mock()
            v3_bad.status_code = 400
            v3_bad.content = b""
            v3_bad.text = '{"error":{"grpcCode":3,"httpCode":400,"message":"Too long text"}}'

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
                        text="x" * 2000,
                        voice="alexander",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="folder",
                        iam_token="token",
                        style="cheerful",
                        use_ssml=False,
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            self.assertEqual(mock_post.call_args_list[0].args[0], self.client.TTS_URL_V3)
            self.assertEqual(mock_post.call_args_list[1].args[0], self.client.TTS_URL)

        asyncio.run(run())

    def test_v1_retries_with_safe_voice_when_voice_is_unsupported(self):
        """v1 should retry once with language-safe voice when provider rejects voice."""

        async def run():
            unsupported_voice = Mock()
            unsupported_voice.status_code = 400
            unsupported_voice.content = b""
            unsupported_voice.text = '{"error_code":"BAD_REQUEST","error_message":"Unsupported voice is requested: dasha"}'

            ok = Mock()
            ok.status_code = 200
            ok.content = b"audio_data"
            ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                side_effect=[unsupported_voice, ok],
            ) as mock_post:
                with patch.object(self.client, "_should_use_v3", return_value=False):
                    out = await self.client.synthesize(
                        text="Привет",
                        voice="dasha",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test",
                        iam_token="token",
                        style="default",
                        use_ssml=False,
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 2)
            first_data = mock_post.call_args_list[0].kwargs["data"]
            second_data = mock_post.call_args_list[1].kwargs["data"]
            self.assertEqual(first_data["voice"], "dasha")
            self.assertEqual(second_data["voice"], "marina")
            self.assertNotIn("role", second_data)

        asyncio.run(run())

    def test_v3_selects_safe_role_before_request_when_unsupported(self):
        """v3 should choose compatible role by profile and avoid role-reject retry."""

        async def run():
            v3_ok = Mock()
            v3_ok.status_code = 200
            v3_ok.content = b"audio_data"
            v3_ok.text = ""

            with patch.object(
                self.client.client,
                "post",
                new_callable=AsyncMock,
                return_value=v3_ok,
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
                        request_id="req-role-1",
                        session_id="sess-role-1",
                    )

            self.assertEqual(out, b"audio_data")
            self.assertEqual(mock_post.call_count, 1)
            request_json = mock_post.call_args.kwargs["json"]
            role_hints = [
                hint.get("role") for hint in request_json.get("hints", []) if "role" in hint
            ]
            self.assertEqual(role_hints, ["cheerful"])

        asyncio.run(run())

    def test_select_compatible_role_uses_profile_priority(self):
        selected = self.client._select_compatible_role(
            "kirill",
            "friendly",
            request_id="req-role-2",
            session_id="sess-role-2",
        )
        self.assertEqual(selected, "cheerful")

    def test_resolve_ultra_voice_params_boosts_dialog_profile(self):
        speed, pitch_shift, role = self.client._resolve_ultra_voice_params(
            text="Это невероятно важно! Ты готов?!",
            voice="dasha",
            style="default",
            mode="dialog",
            speed="1.0",
            pitch_shift=0,
            request_id="req-ultra-1",
            session_id="sess-ultra-1",
            ultra_intensity="max",
        )

        self.assertGreater(float(speed), 1.10)
        self.assertGreaterEqual(pitch_shift, 100)
        self.assertIn(role, {"cheerful", "friendly", "neutral"})

    def test_resolve_ultra_voice_params_respects_intensity_scale(self):
        soft = self.client._resolve_ultra_voice_params(
            text="Это невероятно важно!",
            voice="dasha",
            style="default",
            mode="dialog",
            speed="1.0",
            pitch_shift=0,
            request_id="req-ultra-2",
            session_id="sess-ultra-2",
            ultra_intensity="soft",
        )
        medium = self.client._resolve_ultra_voice_params(
            text="Это невероятно важно!",
            voice="dasha",
            style="default",
            mode="dialog",
            speed="1.0",
            pitch_shift=0,
            request_id="req-ultra-3",
            session_id="sess-ultra-3",
            ultra_intensity="medium",
        )
        maximum = self.client._resolve_ultra_voice_params(
            text="Это невероятно важно!",
            voice="dasha",
            style="default",
            mode="dialog",
            speed="1.0",
            pitch_shift=0,
            request_id="req-ultra-4",
            session_id="sess-ultra-4",
            ultra_intensity="max",
        )

        self.assertLess(float(soft[0]), float(medium[0]))
        self.assertLess(float(medium[0]), float(maximum[0]))
        self.assertLess(soft[1], medium[1])
        self.assertLess(medium[1], maximum[1])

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

    def test_synthesize_robust_retries_on_transport_error(self):
        """synthesize_robust should retry transient transport failures with raised timeout."""

        async def run():
            client = YandexClient(self.mock_sa)
            side_effects = [
                httpx.ReadError("peer closed connection without sending complete message body"),
                b"audio_data",
            ]

            with patch.object(
                client,
                "synthesize",
                new_callable=AsyncMock,
                side_effect=side_effects,
            ) as mock_synthesize:
                result = await client.synthesize_robust(
                    text="test",
                    voice="alena",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id="test_folder",
                    iam_token="test_token",
                    request_id="req-transport",
                    max_transport_retries=3,
                )

            self.assertEqual(result, b"audio_data")
            self.assertEqual(mock_synthesize.call_count, 2)
            first_timeout = mock_synthesize.call_args_list[0].kwargs["request_timeout"]
            second_timeout = mock_synthesize.call_args_list[1].kwargs["request_timeout"]
            self.assertLess(first_timeout, second_timeout)

        asyncio.run(run())

    def test_synthesize_robust_raises_after_transport_retries_exhausted(self):
        """synthesize_robust should fail after all transport retries are exhausted."""

        async def run():
            client = YandexClient(self.mock_sa)

            with patch.object(
                client,
                "synthesize",
                new_callable=AsyncMock,
                side_effect=httpx.RequestError("incomplete chunked read"),
            ) as mock_synthesize:
                with self.assertRaises(YandexAPIError):
                    await client.synthesize_robust(
                        text="test",
                        voice="alena",
                        language="ru-RU",
                        format="mp3",
                        sample_rate="48000",
                        folder_id="test_folder",
                        iam_token="test_token",
                        request_id="req-exhaust",
                        max_transport_retries=3,
                    )

            self.assertEqual(mock_synthesize.call_count, 3)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()

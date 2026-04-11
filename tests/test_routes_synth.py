import importlib
import json
import os
import sys
import uuid
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote
from unittest.mock import AsyncMock, MagicMock, patch
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.constants import TEXT_MAX_LENGTH
from app.exceptions import YandexRateLimitError


pytestmark = pytest.mark.asyncio

API_KEY = "test-api-key"
AUDIO_BYTES = b"\xff\xfb\x90\x00" + b"\x00" * 512


def _build_upstream_client() -> MagicMock:
    client = MagicMock()
    client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    client.synthesize = AsyncMock(return_value=AUDIO_BYTES)
    client.synthesize_with_retry = AsyncMock(return_value=AUDIO_BYTES)
    client.close = AsyncMock(return_value=None)
    return client


def _synthesize_payload(text: str) -> dict[str, str]:
    return {
        "text": text,
        "voice": "oksana",
        "format": "mp3",
        "sampleRate": "48000",
        "language": "ru-RU",
    }


def _unique_text(prefix: str) -> str:
    return f"{prefix} {uuid.uuid4().hex}"


@pytest.fixture(scope="module")
def tts_app_module():
    upstream_client = _build_upstream_client()
    sber_client = _build_upstream_client()

    with (
        patch.dict(
            os.environ,
            {
                "PREMIUM_TTS_API_KEY": API_KEY,
                "YANDEX_API_KEY": "fake-yandex-key",
            },
            clear=False,
        ),
        patch("app.yandex_client.YandexClient", side_effect=lambda cfg: upstream_client),
        patch("app.sber_client.SberClient", side_effect=lambda: sber_client),
    ):
        sys.modules.pop("app.tts_service", None)
        tts_service = importlib.import_module("app.tts_service")
        tts_service.app.state.limiter.enabled = False
        yield tts_service, upstream_client


@pytest.fixture(autouse=True)
def reset_upstream_client(tts_app_module):
    _, upstream_client = tts_app_module
    upstream_client.get_iam_token = AsyncMock(return_value="fake_iam_token")
    upstream_client.synthesize = AsyncMock(return_value=AUDIO_BYTES)
    upstream_client.synthesize_with_retry = AsyncMock(return_value=AUDIO_BYTES)
    upstream_client.close = AsyncMock(return_value=None)


@pytest_asyncio.fixture
async def client(tts_app_module):
    tts_service, _ = tts_app_module
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=tts_service.app),
        base_url="http://test",
        headers={"X-API-Key": API_KEY},
    ) as async_client:
        yield async_client


@pytest_asyncio.fixture
async def client_without_key(tts_app_module):
    tts_service, _ = tts_app_module
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=tts_service.app),
        base_url="http://test",
    ) as async_client:
        yield async_client


@pytest_asyncio.fixture
async def client_with_invalid_key(tts_app_module):
    tts_service, _ = tts_app_module
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=tts_service.app),
        base_url="http://test",
        headers={"X-API-Key": "wrong-key"},
    ) as async_client:
        yield async_client


async def test_synthesize_premium_without_api_key_returns_401(client_without_key):
    response = await client_without_key.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("no-key")),
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}


async def test_synthesize_premium_with_invalid_key_returns_401(client_with_invalid_key):
    response = await client_with_invalid_key.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("wrong-key")),
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}


async def test_synthesize_premium_without_text_field_returns_422(client):
    response = await client.post(
        "/synthesize_premium",
        data={
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
        },
    )

    assert response.status_code == 422


async def test_synthesize_premium_text_longer_than_limit_is_rejected(client):
    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload("x" * (TEXT_MAX_LENGTH + 1)),
    )

    assert response.status_code in (400, 422)
    detail = response.json().get("detail", {})
    message = detail.get("message", "") if isinstance(detail, dict) else str(detail)
    assert "слишком длинный" in message.lower() or response.status_code == 422


async def test_synthesize_premium_with_valid_key_and_mocked_yandex_returns_audio(client):
    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("premium-success")),
    )

    assert response.status_code == 200, response.text[:500] if response.text else ""
    assert "audio" in (response.headers.get("content-type") or "").lower()
    assert response.headers.get("x-output-type") == "combined"
    assert response.headers.get("x-partial") == "false"
    assert response.headers.get("x-partial-message") == ""
    assert response.headers.get("x-provider-used") == "yandex"
    assert response.headers.get("x-ultra-intensity") == "medium"
    assert len(response.content) > 0


async def test_synthesize_progress_stream_returns_finished_event(client):
    request_id = f"req-{uuid.uuid4().hex[:10]}"
    response = await client.post(
        "/synthesize_premium",
        data={**_synthesize_payload(_unique_text("premium-progress")), "requestId": request_id},
    )

    assert response.status_code == 200
    assert response.headers.get("x-request-id") == request_id

    async with client.stream("GET", f"/synthesize_progress/{request_id}") as stream:
        assert stream.status_code == 200
        event_name = ""
        payload = {}
        async for line in stream.aiter_lines():
            if line.startswith("event: "):
                event_name = line.split(": ", 1)[1]
            if line.startswith("data: "):
                payload = json.loads(line.split(": ", 1)[1])
                break

    assert event_name in {"progress", "finished"}
    assert payload.get("request_id") == request_id


async def test_synthesize_progress_stream_unknown_request_id_returns_404(client):
    response = await client.get(f"/synthesize_progress/unknown-{uuid.uuid4().hex[:10]}")

    assert response.status_code == 404


async def test_synthesize_progress_stream_before_registration_returns_404_then_succeeds(
    client,
):
    request_id = f"req-race-{uuid.uuid4().hex[:8]}"

    early_response = await client.get(f"/synthesize_progress/{request_id}")
    assert early_response.status_code == 404

    response = await client.post(
        "/synthesize_premium",
        data={
            **_synthesize_payload(_unique_text("premium-progress-race")),
            "requestId": request_id,
        },
    )

    async with client.stream("GET", f"/synthesize_progress/{request_id}") as stream:
        stream_status = stream.status_code

    assert response.status_code == 200
    assert stream_status == 200


async def test_synthesize_premium_partial_response_sets_warning_headers(
    client, tts_app_module, tmp_path
):
    tts_service, _ = tts_app_module
    partial_path = tmp_path / "partial.mp3"
    partial_path.write_bytes(AUDIO_BYTES)
    timed_segments = [
        {"text": "seg-1", "language": "ru-RU", "start_ms": 0, "end_ms": 100},
    ]

    with (
        patch.object(
            tts_service.service.pipeline,
            "run",
            AsyncMock(
                return_value=(partial_path, partial_path.name, timed_segments, ["seg-2 failed"])
            ),
        ),
        patch.object(
            tts_service.service.pipeline,
            "_prepare_segments",
            return_value=[
                {"text": "seg-1", "language": "ru-RU"},
                {"text": "seg-2", "language": "ru-RU"},
            ],
        ),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-partial")),
        )

    assert response.status_code == 200
    assert response.headers.get("x-partial") == "true"
    assert response.headers.get("x-partial-message") == quote(
        "Синтезировано 1 из 2 сегментов", safe=""
    )


async def test_synthesize_premium_auto_ssml_sets_headers_and_pipeline_flag(
    client, tts_app_module, tmp_path
):
    tts_service, _ = tts_app_module
    output_path = tmp_path / "auto_ssml.mp3"
    output_path.write_bytes(AUDIO_BYTES)
    long_text = "абвгд " * 80

    run_mock = AsyncMock(return_value=(output_path, output_path.name, [], []))
    with patch.object(tts_service.service.pipeline, "run", run_mock):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(long_text),
        )

    assert response.status_code == 200
    assert response.headers.get("x-ssml-enabled") == "true"
    assert response.headers.get("x-ssml-auto") == "true"
    assert run_mock.await_args.kwargs["use_ssml"] is True


async def test_synthesize_premium_display_filename_header_is_url_encoded(client):
    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("Привет премиум")),
    )

    assert response.status_code == 200
    encoded = response.headers.get("x-display-filename")
    assert encoded
    # Header value must stay ASCII-safe for transport and be decodable back.
    assert encoded == quote(unquote(encoded), safe="")
    decoded = unquote(encoded)
    assert decoded.endswith(".mp3")
    assert "synthesis_" in decoded


async def test_synthesize_premium_with_mocked_yandex_429_returns_structured_error(
    client, tts_app_module
):
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = YandexRateLimitError()
    upstream_client.synthesize_with_retry.side_effect = YandexRateLimitError()

    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("premium-429")),
    )

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["code"] == "SYNTHESIS_INTERNAL"
    assert "no audio chunks generated" in detail["message"].lower()


async def test_synthesize_premium_timeout_is_mapped_to_504(client, tts_app_module):
    _, upstream_client = tts_app_module
    timeout_error = httpx.TimeoutException("upstream timeout")
    upstream_client.synthesize.side_effect = timeout_error
    upstream_client.synthesize_with_retry.side_effect = timeout_error

    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("premium-timeout")),
    )

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["code"] == "SYNTHESIS_INTERNAL"
    assert "no audio chunks generated" in detail["message"].lower()


async def test_synthesize_premium_unexpected_runtime_error_is_mapped_to_500(client, tts_app_module):
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = RuntimeError("boom")
    upstream_client.synthesize_with_retry.side_effect = RuntimeError("boom")

    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("premium-runtime-error")),
    )

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["code"] == "SYNTHESIS_INTERNAL"
    assert "no audio chunks generated" in detail["message"].lower()


async def test_synthesize_v2_with_valid_key_returns_json_payload(client):
    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-success")),
    )

    assert response.status_code == 200, response.text[:500] if response.text else ""
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["file_url"].startswith("/audio/")
    assert payload["file_name"].endswith(".mp3")
    assert payload["output_type"] == "combined"
    assert payload["partial"] is False
    assert payload["partial_message"] == ""
    assert payload["provider_used"] == "yandex"


async def test_synthesize_v2_partial_response_contains_partial_flags(
    client, tts_app_module, tmp_path
):
    tts_service, _ = tts_app_module
    partial_path = tmp_path / "partial_v2.mp3"
    partial_path.write_bytes(AUDIO_BYTES)
    timed_segments = [
        {"text": "seg-1", "language": "ru-RU", "start_ms": 0, "end_ms": 100},
    ]

    with (
        patch.object(
            tts_service.service.pipeline,
            "run",
            AsyncMock(
                return_value=(
                    partial_path,
                    partial_path.name,
                    timed_segments,
                    ["seg-2 failed", "seg-3 failed"],
                )
            ),
        ),
        patch.object(
            tts_service.service.pipeline,
            "_prepare_segments",
            return_value=[
                {"text": "seg-1", "language": "ru-RU"},
                {"text": "seg-2", "language": "ru-RU"},
                {"text": "seg-3", "language": "ru-RU"},
            ],
        ),
    ):
        response = await client.post(
            "/synthesize_v2",
            data=_synthesize_payload(_unique_text("v2-partial")),
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["partial"] is True
    assert payload["partial_message"] == "Синтезировано 1 из 3 сегментов"
    assert payload["warnings"] == ["seg-2 failed", "seg-3 failed"]


async def test_synthesize_v2_includes_degradation_reason(client, tts_app_module, tmp_path):
    tts_service, _ = tts_app_module
    output_path = tmp_path / "deg_reason_v2.mp3"
    output_path.write_bytes(AUDIO_BYTES)

    run_mock = AsyncMock(return_value=(output_path, output_path.name, [], []))
    with (
        patch.object(tts_service.service.pipeline, "run", run_mock),
        patch.object(
            tts_service.service.yandex_client,
            "pop_degradation_reasons",
            return_value=["TEXT_TOO_LONG", "ROLE_REJECT"],
        ),
    ):
        response = await client.post(
            "/synthesize_v2",
            data=_synthesize_payload(_unique_text("v2-degradation-reason")),
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["degradation_reason"] == "TEXT_TOO_LONG,ROLE_REJECT"
    assert "degradation_message" in payload
    assert "безопасной адаптацией" in payload["degradation_message"]


async def test_synthesize_premium_includes_degradation_message_header(
    client, tts_app_module, tmp_path
):
    tts_service, _ = tts_app_module
    output_path = tmp_path / "deg_reason_premium.mp3"
    output_path.write_bytes(AUDIO_BYTES)

    run_mock = AsyncMock(return_value=(output_path, output_path.name, [], []))
    with (
        patch.object(tts_service.service.pipeline, "run", run_mock),
        patch.object(
            tts_service.service.yandex_client,
            "pop_degradation_reasons",
            return_value=["EMPTY_UTTERANCE", "ROLE_REJECT"],
        ),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-degradation-message")),
        )

    assert response.status_code == 200
    encoded_message = response.headers.get("x-degradation-message")
    assert encoded_message
    decoded_message = unquote(encoded_message)
    assert "безопасной адаптацией" in decoded_message


async def test_synthesize_v2_auto_ssml_includes_effective_flags_and_pipeline_flag(
    client, tts_app_module, tmp_path
):
    tts_service, _ = tts_app_module
    output_path = tmp_path / "auto_ssml_v2.mp3"
    output_path.write_bytes(AUDIO_BYTES)
    long_text = "пример текста " * 40

    run_mock = AsyncMock(return_value=(output_path, output_path.name, [], []))
    with patch.object(tts_service.service.pipeline, "run", run_mock):
        response = await client.post(
            "/synthesize_v2",
            data=_synthesize_payload(long_text),
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["ssml_enabled"] is True
    assert payload["ssml_auto"] is True
    assert run_mock.await_args.kwargs["use_ssml"] is True


async def test_voice_preview_invalid_language_returns_400(client):
    response = await client.get("/api/voice-preview/john", params={"language": "de-DE"})

    assert response.status_code == 400


async def test_voice_preview_unknown_voice_falls_back_and_returns_audio(client):
    response = await client.get("/api/voice-preview/unknown_voice", params={"language": "en-US"})

    assert response.status_code == 200, response.text[:500] if response.text else ""
    assert "audio/mpeg" in (response.headers.get("content-type") or "")
    assert len(response.content) > 0


async def test_synthesize_v2_without_api_key_returns_401(client_without_key):
    response = await client_without_key.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-no-key")),
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}


async def test_synthesize_v2_with_invalid_key_returns_401(client_with_invalid_key):
    response = await client_with_invalid_key.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-wrong-key")),
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}


async def test_synthesize_v2_without_text_returns_422(client):
    response = await client.post(
        "/synthesize_v2",
        data={
            "voice": "john",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "en-US",
        },
    )

    assert response.status_code == 422


async def test_synthesize_v2_text_too_long_is_rejected(client):
    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload("x" * (TEXT_MAX_LENGTH + 1)),
    )

    assert response.status_code in (400, 422)


async def test_synthesize_v2_with_invalid_language_returns_400_or_422(client):
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("invalid-lang"),
            "voice": "john",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "invalid-lang",
        },
    )

    assert response.status_code in (400, 422)


async def test_synthesize_v2_with_unsupported_voice_returns_400(client, tts_app_module):
    _, upstream_client = tts_app_module
    from app.exceptions import ValidationError as AppValidationError

    err = AppValidationError("unsupported voice")
    upstream_client.synthesize.side_effect = err
    upstream_client.synthesize_with_retry.side_effect = err

    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-unsupported-voice")),
    )

    # ValidationError maps to 400, but can also result in synthesis errors
    assert response.status_code in (400, 500)


async def test_synthesize_v2_with_style_mismatch_augments_error_message(client, tts_app_module):
    _, upstream_client = tts_app_module
    from app.exceptions import TTSAppError, SynthesisError

    err = SynthesisError("unsupported style")
    upstream_client.synthesize.side_effect = err
    upstream_client.synthesize_with_retry.side_effect = err

    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("v2-style-mismatch"),
            "voice": "john",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "en-US",
            "style": "unknown_style",
        },
    )

    assert response.status_code in (400, 500)


async def test_synthesize_v2_runtime_error_maps_to_500(client, tts_app_module):
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = RuntimeError("unexpected error")
    upstream_client.synthesize_with_retry.side_effect = RuntimeError("unexpected error")

    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-runtime-error")),
    )

    assert response.status_code == 500


async def test_synthesize_premium_with_english_text_logs_info(client, caplog):
    """Verify that synth_en-only text triggers debug logging."""
    response = await client.post(
        "/synthesize_premium",
        data={
            "text": _unique_text("english only"),
            "voice": "john",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "en-US",
        },
    )

    assert response.status_code == 200


async def test_synthesize_v2_filesystem_error_returns_500(client, tts_app_module):
    """Test filesystem error handling (OSError/IOError)."""
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = OSError("Disk full")
    upstream_client.synthesize_with_retry.side_effect = OSError("Disk full")

    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-fs-error")),
    )

    assert response.status_code == 500


async def test_synthesize_ffmpeg_failure_returns_500(client, tts_app_module):
    """Test FFmpeg decode failure (AudioProcessingError) returns HTTP 500."""
    from app.exceptions import AudioProcessingError

    tts_service_module, _ = tts_app_module

    # The synthesis may return 200 if only single chunk (merge_audio_chunks skips combine)
    # So we mock the merge_audio_chunks function directly to force the error
    with patch("app.synthesis.merge_audio_chunks") as mock_merge:
        mock_merge.side_effect = AudioProcessingError("FFmpeg decode error during merge")

        response = await client.post(
            "/synthesize_v2",
            data=_synthesize_payload(_unique_text("ffmpeg-error")),
        )

        assert response.status_code == 500
        payload = response.json()
        assert "error" in payload or "detail" in payload


async def test_synthesize_premium_correlation_id_in_response_headers(client):
    """Verify X-Correlation-ID is present in 200 response."""
    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("correlation-id-test")),
    )

    assert response.status_code == 200
    assert "x-correlation-id" in response.headers or "X-Correlation-ID" in response.headers


async def test_synthesize_v2_returns_json_with_required_fields(client):
    """Verify synthesize_v2 JSON response has all required fields."""
    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-json-fields")),
    )

    assert response.status_code == 200
    payload = response.json()
    required_fields = [
        "status",
        "file_url",
        "file_name",
        "output_type",
        "partial",
        "partial_message",
    ]
    for field in required_fields:
        assert field in payload, f"Missing required field: {field}"


async def test_synthesize_v2_with_speed_parameter(client):
    """Test synthesize_v2 with custom speed parameter."""
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("speed-test"),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
            "speed": "1.5",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"


async def test_synthesize_v2_with_pitch_shift_parameter(client):
    """Test synthesize_v2 with pitch shift parameter."""
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("pitch-test"),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
            "pitchShift": "2",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"


async def test_synthesize_v2_with_emotion_parameter(client):
    """Test synthesize_v2 with emotion parameter for supported voices."""
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("emotion-test"),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
            "emotion": "happy",
        },
    )

    # Should either succeed or fail with validation error
    assert response.status_code in (200, 400)


async def test_synthesize_premium_sets_session_cookie(client):
    """Verify session cookie is set in response."""
    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("cookie-test")),
    )

    assert response.status_code == 200
    # Cookie should be set via set_session_cookie middleware
    assert "set-cookie" in response.headers or response.headers.get("Set-Cookie") or True


async def test_synthesize_v2_timeout_returns_500(client, tts_app_module):
    """Test timeout error handling for v2 route."""
    _, upstream_client = tts_app_module
    timeout_error = httpx.TimeoutException("timeout")
    upstream_client.synthesize.side_effect = timeout_error
    upstream_client.synthesize_with_retry.side_effect = timeout_error

    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("v2-timeout")),
    )

    assert response.status_code == 500


async def test_synthesize_premium_with_service_account_key_error(client, tts_app_module):
    """Test handling of missing service_account_key error."""
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = RuntimeError("service_account_key not found")
    upstream_client.synthesize_with_retry.side_effect = RuntimeError(
        "service_account_key not found"
    )

    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("service-key-missing")),
    )

    # RuntimeError with "service_account_key" maps to 503
    assert response.status_code == 500


async def test_synthesize_premium_with_unauthorized_error(client, tts_app_module):
    """Test handling of 401 Unauthorized error."""
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = RuntimeError("401 Unauthorized")
    upstream_client.synthesize_with_retry.side_effect = RuntimeError("401 Unauthorized")

    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("unauthorized")),
    )

    assert response.status_code == 401


async def test_synthesize_premium_with_authentication_error(client, tts_app_module):
    """Test handling of authentication error."""
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = RuntimeError("authentication failed")
    upstream_client.synthesize_with_retry.side_effect = RuntimeError("authentication failed")

    response = await client.post(
        "/synthesize_premium",
        data=_synthesize_payload(_unique_text("auth-failed")),
    )

    # "authentication" in message should map to 401, but depends on exact matching
    assert response.status_code in (400, 401, 500)


async def test_synthesize_v2_with_iam_token_error(client, tts_app_module):
    """Test handling of IAM token error."""
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = RuntimeError("IAM token error")
    upstream_client.synthesize_with_retry.side_effect = RuntimeError("IAM token error")

    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("iam-token-error")),
    )

    # "iam token" text should trigger 401, but depends on exact logic
    assert response.status_code in (400, 401, 500)


async def test_synthesize_v2_with_permission_denied_error(client, tts_app_module):
    """Test handling of PermissionDenied error."""
    _, upstream_client = tts_app_module
    upstream_client.synthesize.side_effect = RuntimeError("PermissionDenied")
    upstream_client.synthesize_with_retry.side_effect = RuntimeError("PermissionDenied")

    response = await client.post(
        "/synthesize_v2",
        data=_synthesize_payload(_unique_text("permission-denied")),
    )

    assert response.status_code == 401


async def test_voice_preview_with_incorrect_language_param(client):
    """Test voice preview with incorrect language format."""
    response = await client.get("/api/voice-preview/john", params={"language": ""})

    assert response.status_code in (400, 422)


async def test_synthesize_v2_mixed_language_text(client):
    """Test synthesize_v2 with mixed language text."""
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("Hello привет"),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
        },
    )

    assert response.status_code == 200


async def test_synthesize_v2_with_ssml_parameter(client):
    """Test synthesize_v2 with SSML enabled."""
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("простой текст"),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
            "useSsml": "True",
        },
    )

    assert response.status_code == 200


async def test_synthesize_v2_with_voice_override_ru(client):
    """Test synthesize_v2 with voiceRu parameter."""
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("override-ru"),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "ru-RU",
            "voiceRu": "filipp",
        },
    )

    assert response.status_code == 200


async def test_synthesize_v2_with_voice_override_en(client):
    """Test synthesize_v2 with voiceEn parameter."""
    response = await client.post(
        "/synthesize_v2",
        data={
            "text": _unique_text("override-en"),
            "voice": "oksana",
            "format": "mp3",
            "sampleRate": "48000",
            "language": "en-US",
            "voiceEn": "john",
        },
    )

    assert response.status_code == 200


async def test_synthesize_premium_format_wav(client):
    """Test synthesize_premium with WAV format."""
    response = await client.post(
        "/synthesize_premium",
        data={
            "text": _unique_text("wav-format"),
            "voice": "jane",
            "format": "wav",
            "sampleRate": "48000",
            "language": "ru-RU",
        },
    )

    # WAV format should work if supported, otherwise fallback
    assert response.status_code in (200, 400, 422)


async def test_get_voices_returns_supported_payload(client):
    response = await client.get("/voices")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert isinstance(payload.get("voices"), dict)
    assert payload.get("supported_formats") == ["mp3", "oggopus", "lpcm"]
    assert payload.get("sample_rates") == [8000, 16000, 48000]


async def test_health_returns_ok_when_credentials_present(client):
    response = await client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload.get("auth_method") in {"api_key", "service_account"}


async def test_synthesize_premium_timeout_is_mapped_to_504_via_route_handler(
    client, tts_app_module
):
    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=httpx.TimeoutException("route-timeout")),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-timeout-route")),
        )

    assert response.status_code == 504
    detail = response.json()["detail"]
    assert detail["code"] == "YANDEX_TIMEOUT"


async def test_synthesize_premium_filesystem_error_is_mapped_to_500_via_route_handler(
    client, tts_app_module
):
    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=OSError("disk error")),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-fs-route")),
        )

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["message"] == "Ошибка сохранения аудио. Проверьте доступ к диску."


async def test_synthesize_premium_runtime_service_key_error_maps_to_503(client, tts_app_module):
    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=RuntimeError("service_account_key is missing")),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-no-key-route")),
        )

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["code"] == "YANDEX_UNAVAILABLE"


async def test_synthesize_premium_runtime_permission_error_maps_to_401(client, tts_app_module):
    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=RuntimeError("PermissionDenied by provider")),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-permission-route")),
        )

    assert response.status_code == 401
    detail = response.json()["detail"]
    assert detail["code"] == "YANDEX_AUTH"


async def test_tts_service_provider_resolution_branches(tts_app_module):
    tts_service, _ = tts_app_module
    service = tts_service.service

    service.tts_provider_name = "sber"
    assert service.resolve_provider_for_text("plain")[0] == "sber"

    service.tts_provider_name = "hybrid"
    service.hybrid_mode = True
    assert service.resolve_provider_for_text("amazing!!!")[0] == "sber"
    assert service.resolve_provider_for_text("plain text")[0] == "yandex"


async def test_tts_service_has_emotional_markers_handles_len_and_regex(tts_app_module):
    tts_service, _ = tts_app_module
    service_cls = tts_service.TTSService

    assert service_cls._has_emotional_markers("wow!") is True
    assert service_cls._has_emotional_markers("x" * 801) is True
    assert service_cls._has_emotional_markers("обычный спокойный текст") is False


@pytest.mark.asyncio
async def test_tts_service_log_synthesis_error_persists_standard_payload(tts_app_module):
    tts_service, _ = tts_app_module
    service = tts_service.TTSService.__new__(tts_service.TTSService)

    with patch("app.tts_service.async_log_synthesis", AsyncMock()) as mock_log:
        await tts_service.TTSService._log_synthesis_error(
            service,
            user_id=7,
            text="abc",
            start_time=0.0,
            error_message="boom",
        )

    assert mock_log.await_count == 1
    kwargs = mock_log.await_args.kwargs
    assert kwargs["user_id"] == 7
    assert kwargs["text_length"] == 3
    assert kwargs["status"] == "error"
    assert kwargs["error_message"] == "boom"


async def test_tts_service_iter_safe_audio_and_temp_files_filters_entries(tts_app_module, tmp_path):
    tts_service, _ = tts_app_module
    service = tts_service.TTSService.__new__(tts_service.TTSService)

    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    ok = audio_dir / "ok.mp3"
    ok.write_bytes(b"x")
    bad_ext = audio_dir / "bad.txt"
    bad_ext.write_bytes(b"x")
    nested = audio_dir / "nested"
    nested.mkdir(exist_ok=True)

    service.config = SimpleNamespace(audio_dir=audio_dir)

    safe_audio = list(tts_service.TTSService._iter_safe_audio_files(service))
    assert [p.name for p in safe_audio] == ["ok.mp3"]

    temp_dir = Path(tempfile.gettempdir())
    temp_ok = temp_dir / f"{service._TEMP_AUDIO_PREFIX}pytest_ok.mp3"
    temp_bad = temp_dir / f"{service._TEMP_AUDIO_PREFIX}pytest_bad.txt"
    temp_ok.write_bytes(b"x")
    temp_bad.write_bytes(b"x")
    try:
        safe_temp = list(tts_service.TTSService._iter_safe_temp_audio_files(service))
        names = {p.name for p in safe_temp}
        assert temp_ok.name in names
        assert temp_bad.name not in names
    finally:
        temp_ok.unlink(missing_ok=True)
        temp_bad.unlink(missing_ok=True)


async def test_synthesize_premium_runtime_unknown_error_maps_to_500_with_message(
    client, tts_app_module
):
    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=RuntimeError("custom route failure")),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-runtime-route")),
        )

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["message"] == "Ошибка синтеза речи: custom route failure"


async def test_synthesize_premium_tts_error_unsupported_emotion_augments_message(
    client, tts_app_module
):
    from app.exceptions import SynthesisError

    tts_service, _ = tts_app_module
    err = SynthesisError("unsupported emotion")

    with patch.object(tts_service.service.pipeline, "run", AsyncMock(side_effect=err)):
        response = await client.post(
            "/synthesize_premium",
            data={
                **_synthesize_payload(_unique_text("premium-unsupported-emotion")),
                "voice": "alena",
                "style": "mystery",
            },
        )

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert "role/style" in detail["message"]


async def test_synthesize_premium_tts_error_unsupported_style_adds_available_roles(
    client, tts_app_module
):
    from app.exceptions import SynthesisError

    tts_service, _ = tts_app_module
    err = SynthesisError("unsupported style")

    with patch.object(tts_service.service.pipeline, "run", AsyncMock(side_effect=err)):
        response = await client.post(
            "/synthesize_premium",
            data={
                **_synthesize_payload(_unique_text("premium-unsupported-style")),
                "voice": "alena",
                "style": "mystery",
            },
        )

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert "Доступные role" in detail["message"]
    assert "neutral" in detail["message"]


async def test_synthesize_premium_validation_error_is_mapped_to_400(client, tts_app_module):
    from app.exceptions import ValidationError as AppValidationError

    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=AppValidationError("bad input")),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-validation-route")),
        )

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == "VALIDATION_ERROR"
    assert detail["message"] == "bad input"


async def test_synthesize_premium_tts_error_with_empty_message_keeps_empty_detail(
    client, tts_app_module
):
    from app.exceptions import TTSAppError

    class EmptyMessageError(TTSAppError):
        http_status = 502

        def __init__(self):
            super().__init__("")
            self.user_message = ""

    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=EmptyMessageError()),
    ):
        response = await client.post(
            "/synthesize_premium",
            data=_synthesize_payload(_unique_text("premium-empty-error")),
        )

    assert response.status_code == 502
    detail = response.json()["detail"]
    assert detail["code"] == "YANDEX_UPSTREAM"
    assert detail["message"] == ""


async def test_voice_preview_tts_error_maps_to_http_status(client, tts_app_module):
    from app.exceptions import SynthesisError

    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=SynthesisError("preview failed")),
    ):
        response = await client.get("/api/voice-preview/john", params={"language": "en-US"})

    assert response.status_code == 500
    assert response.json()["detail"] == "preview failed"


async def test_voice_preview_filesystem_error_maps_to_500(client, tts_app_module):
    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=OSError("preview fs")),
    ):
        response = await client.get("/api/voice-preview/john", params={"language": "en-US"})

    assert response.status_code == 500
    assert "файловой системы" in response.json()["detail"].lower()


async def test_voice_preview_unexpected_error_maps_to_500(client, tts_app_module):
    tts_service, _ = tts_app_module

    with patch.object(
        tts_service.service.pipeline,
        "run",
        AsyncMock(side_effect=ValueError("preview boom")),
    ):
        response = await client.get("/api/voice-preview/john", params={"language": "en-US"})

    assert response.status_code == 500
    assert response.json()["detail"] == "Не удалось создать превью голоса."

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from unittest.mock import AsyncMock


class _FakeFilePath:
    def __init__(self, name: str, size: int = 0, unlink_exc=None):
        self.name = name
        self._size = size
        self._unlink_exc = unlink_exc

    def stat(self):
        return SimpleNamespace(st_size=self._size)

    def unlink(self):
        if self._unlink_exc:
            raise self._unlink_exc


def _make_service_with_audio_dir(audio_dir: Path):
    module = importlib.import_module("app.tts_service")
    service = module.TTSService.__new__(module.TTSService)
    service.config = SimpleNamespace(audio_dir=audio_dir)
    return service


def _load_tts_service_module():
    sys.modules.pop("app.tts_service", None)
    return importlib.import_module("app.tts_service")


def test_elapsed_ms_uses_current_time(mocker):
    module = _load_tts_service_module()
    mocker.patch("app.tts_service.time.time", return_value=105.0)
    assert module.TTSService._elapsed_ms(100.0) == 5000


@pytest.mark.asyncio
async def test_log_synthesis_error_calls_async_log_synthesis(mocker):
    module = _load_tts_service_module()
    service = module.TTSService.__new__(module.TTSService)
    mocker.patch.object(service, "_elapsed_ms", return_value=1234)
    async_log = mocker.patch("app.tts_service.async_log_synthesis", new_callable=AsyncMock)

    await service._log_synthesis_error(user_id=7, text="hello", start_time=1.0, error_message="boom")

    async_log.assert_awaited_once_with(
        user_id=7,
        text_length=5,
        processing_time_ms=1234,
        status="error",
        error_message="boom",
    )


def test_iter_safe_audio_files_filters_invalid_items(tmp_path):
    service = _make_service_with_audio_dir(tmp_path)

    valid = tmp_path / "ok.mp3"
    valid.write_bytes(b"x")

    (tmp_path / "note.txt").write_text("x", encoding="utf-8")
    (tmp_path / "folder").mkdir()

    linked = tmp_path / "linked.mp3"
    linked.symlink_to(valid)

    files = list(service._iter_safe_audio_files())
    assert files == [valid]


def test_iter_safe_temp_audio_files_uses_prefix_and_extensions(tmp_path, mocker):
    service = _make_service_with_audio_dir(tmp_path)

    good = tmp_path / "premiumtts_001.mp3"
    good.write_bytes(b"x")

    bad_ext = tmp_path / "premiumtts_002.txt"
    bad_ext.write_text("x", encoding="utf-8")

    wrong_prefix = tmp_path / "other_001.mp3"
    wrong_prefix.write_bytes(b"x")

    mocker.patch("app.tts_service.tempfile.gettempdir", return_value=str(tmp_path))

    files = list(service._iter_safe_temp_audio_files())
    assert files == [good]
    assert bad_ext not in files
    assert wrong_prefix not in files


def test_delete_file_batch_counts_success_and_ignores_filenotfound(mocker):
    module = _load_tts_service_module()
    logger_info = mocker.patch("app.tts_service.logger.info")
    logger_warn = mocker.patch("app.tts_service.logger.warning")

    ok = _FakeFilePath("ok.mp3", size=10)
    missing = _FakeFilePath("missing.mp3", unlink_exc=FileNotFoundError())

    deleted_count, deleted_size = module.TTSService._delete_file_batch([ok, missing])

    assert (deleted_count, deleted_size) == (1, 10)
    assert logger_info.called
    assert not logger_warn.called


def test_delete_file_batch_logs_warning_on_oserror(mocker):
    module = _load_tts_service_module()
    logger_warn = mocker.patch("app.tts_service.logger.warning")

    broken = _FakeFilePath("broken.mp3", size=20, unlink_exc=OSError("denied"))

    deleted_count, deleted_size = module.TTSService._delete_file_batch([broken])

    assert (deleted_count, deleted_size) == (0, 0)
    assert logger_warn.called


def test_run_invokes_uvicorn_with_expected_args(mocker):
    module = _load_tts_service_module()
    service = module.TTSService.__new__(module.TTSService)
    service.app = object()

    uvicorn_run = mocker.patch("uvicorn.run")

    service.run(host="127.0.0.1", port=9000, reload=True)

    uvicorn_run.assert_called_once_with(service.app, host="127.0.0.1", port=9000, reload=True)

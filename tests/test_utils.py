import pathlib

from app.utils import FormatUtils, PathUtils, ValidationUtils


def test_is_valid_email_accepts_and_rejects_common_cases():
    assert ValidationUtils.is_valid_email("john.doe+tag@example.com") is True
    assert ValidationUtils.is_valid_email("invalid-email") is False
    assert ValidationUtils.is_valid_email("broken@domain") is False


def test_sanitize_filename_replaces_invalid_chars_and_trims_edges():
    raw = '  ..my<bad>:file?.txt.. '
    assert ValidationUtils.sanitize_filename(raw) == "my_bad__file_.txt"


def test_sanitize_filename_limits_length_but_keeps_extension():
    raw = "a" * 60 + ".mp3"
    sanitized = ValidationUtils.sanitize_filename(raw, max_length=20)
    assert sanitized.endswith(".mp3")
    assert len(sanitized) <= 20


def test_sanitize_filename_returns_unnamed_for_empty_result():
    assert ValidationUtils.sanitize_filename("....   ") == "unnamed"


def test_validate_text_length_handles_short_long_and_valid_text():
    ok, err = ValidationUtils.validate_text_length("   ", min_length=1, max_length=10)
    assert ok is False
    assert "at least" in err

    ok, err = ValidationUtils.validate_text_length("x" * 11, min_length=1, max_length=10)
    assert ok is False
    assert "must not exceed" in err

    ok, err = ValidationUtils.validate_text_length("hello", min_length=1, max_length=10)
    assert (ok, err) == (True, None)


def test_format_file_size_covers_multiple_units():
    assert FormatUtils.format_file_size(500) == "500.0 B"
    assert FormatUtils.format_file_size(1024) == "1.0 KB"
    assert FormatUtils.format_file_size(1024 * 1024) == "1.0 MB"


def test_format_duration_covers_seconds_minutes_and_hours():
    assert FormatUtils.format_duration(12.34) == "12.3s"
    assert FormatUtils.format_duration(125) == "2m 5s"
    assert FormatUtils.format_duration(3665) == "1h 1m"


def test_truncate_text_returns_original_or_truncated_text():
    assert FormatUtils.truncate_text("short", max_length=10) == "short"
    assert FormatUtils.truncate_text("0123456789", max_length=7, suffix="...") == "0123..."


def test_ensure_directory_creates_path(tmp_path):
    target = tmp_path / "nested" / "dir"
    returned = PathUtils.ensure_directory(target)
    assert target.exists() and target.is_dir()
    assert returned == target


def test_safe_delete_file_returns_true_when_deleted(tmp_path):
    p = tmp_path / "to_delete.txt"
    p.write_text("data", encoding="utf-8")

    assert PathUtils.safe_delete_file(p) is True
    assert not p.exists()


def test_safe_delete_file_returns_false_for_missing_or_non_file(tmp_path):
    missing = tmp_path / "missing.txt"
    folder = tmp_path / "folder"
    folder.mkdir()

    assert PathUtils.safe_delete_file(missing) is False
    assert PathUtils.safe_delete_file(folder) is False


def test_safe_delete_file_logs_and_returns_false_on_oserror(tmp_path, mocker):
    p = tmp_path / "protected.txt"
    p.write_text("data", encoding="utf-8")

    mocker.patch("pathlib.Path.unlink", side_effect=OSError("denied"))
    debug_spy = mocker.patch("app.utils.logger.debug")

    assert PathUtils.safe_delete_file(p) is False
    assert debug_spy.called


def test_get_unique_filename_returns_base_then_increments(tmp_path):
    first = PathUtils.get_unique_filename(tmp_path, "audio", "mp3")
    assert first == tmp_path / "audio.mp3"

    first.write_text("x", encoding="utf-8")
    second = PathUtils.get_unique_filename(tmp_path, "audio", ".mp3")
    assert second == tmp_path / "audio_1.mp3"

    second.write_text("x", encoding="utf-8")
    third = PathUtils.get_unique_filename(tmp_path, "audio", "mp3")
    assert third == tmp_path / "audio_2.mp3"

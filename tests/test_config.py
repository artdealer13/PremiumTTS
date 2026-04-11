import json
from pathlib import Path

import pytest

from app.config import Config, settings


def test_config_init_creates_required_directories(tmp_path, mocker):
    setup_mock = mocker.patch.object(Config, "_setup_loguru")
    load_mock = mocker.patch.object(Config, "_load_service_account", return_value={})
    validate_mock = mocker.patch.object(Config, "_validate_config")

    cfg = Config(tmp_path)

    assert cfg.audio_dir.exists()
    assert cfg.static_dir.exists()
    assert cfg.templates_dir.exists()
    assert cfg.logs_dir.exists()
    setup_mock.assert_called_once()
    load_mock.assert_called_once()
    # __init__ currently calls _validate_config twice
    assert validate_mock.call_count == 2


def test_load_service_account_returns_empty_when_file_not_found(tmp_path, mocker, monkeypatch):
    cfg = Config.__new__(Config)
    cfg.base_dir = tmp_path

    monkeypatch.setenv("YANDEX_KEY_PATH", "")
    monkeypatch.setattr(settings, "yandex_key_path", "missing.json")
    warning_spy = mocker.patch("app.config.logger.warning")

    assert cfg._load_service_account() == {}
    assert warning_spy.called


def test_load_service_account_uses_env_path_when_exists(tmp_path, mocker, monkeypatch):
    cfg = Config.__new__(Config)
    cfg.base_dir = tmp_path

    env_file = tmp_path / "sa_env.json"
    env_file.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("YANDEX_KEY_PATH", str(env_file))
    monkeypatch.setattr(settings, "yandex_key_path", "missing.json")

    parse_mock = mocker.patch.object(cfg, "_parse_service_account", return_value={"folder_id": "x"})

    result = cfg._load_service_account()

    assert result == {"folder_id": "x"}
    parse_mock.assert_called_once_with(env_file)


def test_parse_service_account_invalid_json_raises_value_error(tmp_path):
    cfg = Config.__new__(Config)

    broken = tmp_path / "broken.json"
    broken.write_text("{not-json", encoding="utf-8")

    with pytest.raises(ValueError, match="неверный JSON"):
        cfg._parse_service_account(broken)


def test_parse_service_account_normalizes_private_key_and_sets_folder(tmp_path, monkeypatch, mocker):
    cfg = Config.__new__(Config)

    payload = {
        "service_account_id": "sa",
        "private_key": "line1\\nline2\\r\\nline3",
        "id": "kid",
    }
    p = tmp_path / "sa.json"
    p.write_text(json.dumps(payload), encoding="utf-8")

    monkeypatch.setattr(settings, "yandex_folder_id", "folder-from-settings")
    info_spy = mocker.patch("app.config.logger.info")

    account = cfg._parse_service_account(p)

    assert account["folder_id"] == "folder-from-settings"
    assert "\\n" not in account["private_key"]
    assert "line1\nline2\nline3" == account["private_key"]
    assert info_spy.called


def test_parse_service_account_raises_when_folder_id_missing(tmp_path, monkeypatch):
    cfg = Config.__new__(Config)

    payload = {
        "service_account_id": "sa",
        "private_key": "line1",
        "id": "kid",
    }
    p = tmp_path / "sa.json"
    p.write_text(json.dumps(payload), encoding="utf-8")

    monkeypatch.setattr(settings, "yandex_folder_id", "")
    monkeypatch.delenv("YC_FOLDER_ID", raising=False)

    with pytest.raises(ValueError, match="folder_id не найден"):
        cfg._parse_service_account(p)


def test_validate_config_logs_warning_when_no_credentials(mocker, monkeypatch):
    cfg = Config.__new__(Config)
    cfg.service_account = None

    monkeypatch.setattr(settings, "yandex_api_key", "")
    warn_spy = mocker.patch("app.config.logger.warning")

    cfg._validate_config()

    assert warn_spy.called


def test_validate_config_logs_api_key_branch(mocker, monkeypatch):
    cfg = Config.__new__(Config)
    cfg.service_account = None

    monkeypatch.setattr(settings, "yandex_api_key", "A" * 30)
    monkeypatch.setattr(settings, "yandex_folder_id", "folder-123")
    info_spy = mocker.patch("app.config.logger.info")

    cfg._validate_config()

    messages = "\n".join(str(call.args[0]) for call in info_spy.call_args_list if call.args)
    assert "YANDEX_API_KEY configured" in messages
    assert "YANDEX_FOLDER_ID" in messages


def test_validate_config_logs_service_account_branch(mocker, monkeypatch):
    cfg = Config.__new__(Config)
    cfg.service_account = {"folder_id": "sa-folder"}

    monkeypatch.setattr(settings, "yandex_api_key", "")
    info_spy = mocker.patch("app.config.logger.info")

    cfg._validate_config()

    messages = "\n".join(str(call.args[0]) for call in info_spy.call_args_list if call.args)
    assert "Service account loaded" in messages
    assert "sa-folder" in messages

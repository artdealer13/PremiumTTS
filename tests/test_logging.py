"""Tests for project logging configuration (loguru + frontend_events logger)."""

import logging
import time

from loguru import logger

from app.config import Config


def _wait_for_file(path, timeout_s=1.5):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if path.exists():
            return True
        time.sleep(0.02)
    return False


def test_setup_loguru_writes_expected_log_files(tmp_path):
    cfg = Config.__new__(Config)
    cfg.logs_dir = tmp_path / "logs"

    cfg._setup_loguru()

    logger.info("smoke-info")
    logger.warning("smoke-warning")
    logger.debug("smoke-debug")

    app_log = cfg.logs_dir / "app.log"
    errors_log = cfg.logs_dir / "errors.log"
    debug_log = cfg.logs_dir / "debug.log"
    jsonl_log = cfg.logs_dir / "app.jsonl"

    assert _wait_for_file(app_log)
    assert _wait_for_file(errors_log)
    assert _wait_for_file(debug_log)
    assert _wait_for_file(jsonl_log)


def test_frontend_events_logger_is_configured_and_not_duplicated(tmp_path):
    cfg = Config.__new__(Config)
    cfg.logs_dir = tmp_path / "logs"

    cfg._setup_loguru()
    cfg._setup_loguru()

    frontend_logger = logging.getLogger("frontend_events")
    assert frontend_logger.propagate is False
    assert len(frontend_logger.handlers) == 1

    frontend_logger.info('{"event":"ui-smoke"}')

    frontend_log_file = cfg.logs_dir / "frontend_events.log"
    assert frontend_log_file.exists()
    content = frontend_log_file.read_text(encoding="utf-8")
    assert '"event":"ui-smoke"' in content

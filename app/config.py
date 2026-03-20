"""
Configuration management for the TTS application.
Handles directory setup, logging, and service account loading.
"""

import json
import os
import uuid
from pathlib import Path
from typing import Dict, Any

from loguru import logger
from asgi_correlation_id import correlation_id

from .settings import settings


SESSION_ID = uuid.uuid4().hex[:8]


class Config:
    """
    Application configuration manager.

    Responsibilities:
    - Create and manage application directories
    - Setup loguru logging with rotation
    - Load Yandex service account credentials

    Attributes:
        base_dir: Root directory of the application
        audio_dir: Directory for generated audio files
        static_dir: Directory for static assets
        templates_dir: Directory for HTML templates
        logs_dir: Directory for log files
        service_account: Yandex service account credentials
    """

    def __init__(self, base_dir: Path):
        """
        Initialize configuration.

        Args:
            base_dir: Root directory of the application
        """
        self.base_dir = base_dir
        self.audio_dir = base_dir / "audio_files"
        self.static_dir = base_dir / "static"
        self.templates_dir = base_dir / "templates"
        self.logs_dir = base_dir / "logs"

        # Create directories if they don't exist
        self._create_directories()

        # Setup loguru logging
        self._setup_loguru()

        # Load service account
        self.service_account = self._load_service_account()

        # Validate configuration
        self._validate_config()

        # Validate configuration
        self._validate_config()

    def _create_directories(self) -> None:
        """Create all required directories."""
        for directory in [self.audio_dir, self.static_dir, self.templates_dir, self.logs_dir]:
            directory.mkdir(exist_ok=True, parents=True)

    def _setup_loguru(self) -> None:
        import sys as _sys, logging as _logging

        log_dir = self.logs_dir
        log_dir.mkdir(parents=True, exist_ok=True)

        # Подавить HTTP-шум (оставить как есть)
        _logging.getLogger("httpcore").setLevel(_logging.WARNING)
        _logging.getLogger("httpx").setLevel(_logging.WARNING)
        _logging.getLogger("multipart").setLevel(_logging.WARNING)

        # Dedicated frontend events logger: raw JSON line per event.
        frontend_logger = _logging.getLogger("frontend_events")
        frontend_logger.setLevel(_logging.INFO)
        frontend_logger.propagate = False
        frontend_logger.handlers.clear()

        frontend_file = _logging.FileHandler(log_dir / "frontend_events.log", encoding="utf-8")
        frontend_file.setLevel(_logging.INFO)
        frontend_file.setFormatter(_logging.Formatter("%(message)s"))
        frontend_logger.addHandler(frontend_file)

        logger.remove()

        # Patcher для correlation ID (оставить как есть)
        logger.configure(
            extra={"request_id": "no-id", "session_id": SESSION_ID},
            patcher=lambda record: record["extra"].__setitem__(
                "request_id",
                correlation_id.get() or record["extra"].get("request_id", "no-id"),
            ),
        )

        # 1. Консоль — INFO+ с цветами
        logger.add(
            _sys.stderr,
            format=(
                "<green>{time:HH:mm:ss}</green> | "
                "<level>{level: <8}</level> | "
                "<cyan>{extra[request_id]:.8}</cyan> | "
                "<dim>{name}:{line}</dim> | "
                "<level>{message}</level>"
            ),
            level=settings.log_level,
            colorize=True,
            filter=lambda r: r["level"].no >= 20,
        )

        # 2. app.log — INFO+ с именем модуля
        logger.add(
            str(log_dir / "app.log"),
            format=(
                "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | "
                f"sess={SESSION_ID} | "
                "{extra[request_id]:.8} | {name}:{line} | {message}"
            ),
            level="INFO",
            rotation="5 MB",
            retention=3,
            compression="zip",
            encoding="utf-8",
            enqueue=True,
            filter=lambda r: r["level"].no >= 20,
        )

        # 3. errors.log — только WARNING+
        logger.add(
            str(log_dir / "errors.log"),
            format=(
                "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | "
                f"sess={SESSION_ID} | "
                "{extra[request_id]:.8} | {name}:{line} | {message}\n{exception}"
            ),
            level="WARNING",
            rotation="2 MB",
            retention=5,
            compression="zip",
            encoding="utf-8",
            enqueue=True,
        )

        # 4. debug.log — всё включая DEBUG
        logger.add(
            str(log_dir / "debug.log"),
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
                f"sess={SESSION_ID} | "
                "{extra[request_id]:.8} | {name}:{line} | {message}"
            ),
            level="DEBUG",
            rotation="10 MB",
            retention=2,
            compression="zip",
            encoding="utf-8",
            enqueue=True,
            filter=lambda r: (
                r["name"].startswith("app.")
                and "httpcore" not in r["name"]
                and "httpx" not in r["name"]
            ),
        )

        # 5. app.jsonl — INFO+ JSON с ротацией (serialize=True)
        logger.add(
            str(log_dir / "app.jsonl"),
            serialize=True,
            level="INFO",
            rotation="10 MB",
            retention=3,
            compression="zip",
            encoding="utf-8",
            enqueue=True,
            filter=lambda r: r["level"].no >= 20,
        )

        logger.info(
            "Logging configured | "
            "app.log=INFO+ | errors.log=WARNING+ | debug.log=DEBUG+ | frontend_events.log=JSONL"
        )

    def _load_service_account(self) -> Dict[str, Any]:
        """
        Load Yandex service account key from JSON file.

        Search order:
        1. base_dir/<yandex_key_path from settings>
        2. base_dir/../<yandex_key_path>
        3. Path from YANDEX_KEY_PATH environment variable

        Also fixes common issues:
        - Converts literal \\n to actual newlines in private_key
        - Loads folder_id from settings or environment

        Returns:
            Service account dictionary with keys:
            - service_account_id
            - private_key
            - id
            - folder_id

            Returns empty dict if file not found (app will run but synthesis fails)

        Raises:
            ValueError: If JSON is invalid or folder_id is missing
        """
        env_path = os.environ.get("YANDEX_KEY_PATH", "").strip()

        # Search for service account key in multiple locations
        search_paths = [
            self.base_dir / settings.yandex_key_path,
            self.base_dir.parent / settings.yandex_key_path,
            Path(env_path) if env_path else None,
        ]

        for path in search_paths:
            if path and path.exists():
                return self._parse_service_account(path)

        # Not found - log warning but don't crash
        logger.warning(
            "service_account_key.json не найден — приложение запустится, "
            "синтез недоступен. См. YANDEX_KEY_PROMPT.md"
        )
        return {}

    def _parse_service_account(self, path: Path) -> Dict[str, Any]:
        """
        Parse and validate service account JSON file.

        Args:
            path: Path to service account JSON file

        Returns:
            Parsed and validated service account data

        Raises:
            ValueError: If JSON is invalid or required fields are missing
        """
        try:
            with open(path, "r", encoding="utf-8") as f:
                account = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"service_account_key.json: неверный JSON ({e})") from e

        # Fix private_key: literal \n or \r\n -> real newlines (PEM requires them)
        pk = account.get("private_key", "")
        if pk:
            if "\\n" in pk or "\\r" in pk:
                pk = pk.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
                account["private_key"] = pk

        # Load folder_id from settings/environment if available
        folder_id = settings.yandex_folder_id or os.environ.get("YC_FOLDER_ID", "")
        if folder_id:
            account["folder_id"] = folder_id

        # Validate folder_id exists
        if not account.get("folder_id"):
            raise ValueError("folder_id не найден. Добавьте в JSON или .env: YANDEX_FOLDER_ID=...")

        logger.info(f"Service account loaded successfully from {path}")
        return account

    def _validate_config(self) -> None:
        """Validate critical configuration on startup."""
        # Check if any auth method is configured
        has_api_key = bool(settings.yandex_api_key)
        has_service_account = self.service_account is not None

        if not has_api_key and not has_service_account:
            logger.warning(
                "⚠️  NO YANDEX CREDENTIALS CONFIGURED\n"
                "   App will start but synthesis will fail with 401 errors.\n"
                "   Solution:\n"
                "   1. Run: ./start_premium.sh (loads yandex_api_env.sh)\n"
                "   2. OR add service_account_key.json to project root\n"
                "   See: YANDEX_SETUP.md or QUICKSTART.md"
            )
        elif has_api_key:
            key_preview = settings.yandex_api_key[:20] + "..."
            logger.info(f"✅ YANDEX_API_KEY configured: {key_preview}")
            if settings.yandex_folder_id:
                logger.info(f"✅ YANDEX_FOLDER_ID: {settings.yandex_folder_id}")
        elif has_service_account:
            folder = self.service_account.get("folder_id", "unknown")
            logger.info(f"✅ Service account loaded (folder: {folder})")

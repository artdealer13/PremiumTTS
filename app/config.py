"""
Configuration management for the TTS application.
Handles directory setup, logging, and service account loading.
"""
import json
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class Config:
    """
    Application configuration manager.
    
    Responsibilities:
    - Create and manage application directories
    - Setup file logging with rotation
    - Load Yandex service account credentials
    
    Attributes:
        base_dir: Root directory of the application
        audio_dir: Directory for generated audio files
        static_dir: Directory for static assets
        templates_dir: Directory for HTML templates
        logs_dir: Directory for log files
        service_account: Yandex service account credentials
    """
    
    # Logging configuration
    LOG_MAX_BYTES = 10 * 1024 * 1024  # 10 MB per file
    LOG_BACKUP_COUNT = 5  # Keep 5 backup files
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    LOG_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'
    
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
        
        # Setup file logging
        self._setup_file_logging()
        
        # Load service account
        self.service_account = self._load_service_account()
    
    def _create_directories(self) -> None:
        """Create all required directories."""
        for directory in [self.audio_dir, self.static_dir, self.templates_dir, self.logs_dir]:
            directory.mkdir(exist_ok=True, parents=True)
    
    def _setup_file_logging(self) -> None:
        """
        Setup file logging with rotation.
        
        Configures rotating file handler with:
        - Max 10MB per file
        - 5 backup files
        - UTF-8 encoding
        - DEBUG level logging
        """
        log_file = self.logs_dir / "premium_tts.log"
        
        # Create rotating file handler
        file_handler = RotatingFileHandler(
            str(log_file),
            maxBytes=self.LOG_MAX_BYTES,
            backupCount=self.LOG_BACKUP_COUNT,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        
        # Set formatter
        formatter = logging.Formatter(
            self.LOG_FORMAT,
            datefmt=self.LOG_DATE_FORMAT
        )
        file_handler.setFormatter(formatter)
        
        # Add handler to root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)
        root_logger.addHandler(file_handler)
        
        logger.info(f"File logging configured: {log_file}")
    
    def _load_service_account(self) -> Dict[str, Any]:
        """
        Load Yandex service account key from JSON file.
        
        Search order:
        1. base_dir/service_account_key.json
        2. base_dir/../service_account_key.json
        3. Path from YANDEX_KEY_PATH environment variable
        
        Also fixes common issues:
        - Converts literal \\n to actual newlines in private_key
        - Loads folder_id from YANDEX_FOLDER_ID or YC_FOLDER_ID env vars
        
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
            self.base_dir / "service_account_key.json",
            self.base_dir.parent / "service_account_key.json",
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
        
        # Load folder_id from environment if available
        env_folder_id = os.environ.get("YANDEX_FOLDER_ID") or os.environ.get("YC_FOLDER_ID")
        if env_folder_id:
            account["folder_id"] = env_folder_id
        
        # Validate folder_id exists
        if not account.get("folder_id"):
            raise ValueError(
                "folder_id не найден. Добавьте в JSON или: export YANDEX_FOLDER_ID=..."
            )
        
        logger.info(f"Service account loaded successfully from {path}")
        return account

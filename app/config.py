"""Configuration management"""
import json
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)

class Config:
    """Application configuration"""
    
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.audio_dir = base_dir / "audio_files"
        self.static_dir = base_dir / "static"
        self.templates_dir = base_dir / "templates"
        self.logs_dir = base_dir / "logs"
        
        # Create directories
        self.audio_dir.mkdir(exist_ok=True)
        self.static_dir.mkdir(exist_ok=True)
        self.templates_dir.mkdir(exist_ok=True)
        self.logs_dir.mkdir(exist_ok=True)
        
        # Setup file logging
        self._setup_file_logging()
        
        # Load service account
        self.service_account = self._load_service_account()
    
    def _setup_file_logging(self):
        """Setup file logging with rotation"""
        log_file = self.logs_dir / "premium_tts.log"
        
        # Create rotating file handler
        # Max 10MB per file, keep 5 backup files
        file_handler = RotatingFileHandler(
            str(log_file),
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)  # Log everything for debugging
        
        # Format: timestamp - logger - level - message
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        
        # Add handler to root logger and set level
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)  # Корневой логгер пропускает всё
        root_logger.addHandler(file_handler)
        
        logger.info(f"File logging configured: {log_file}")
    
    def _load_service_account(self) -> Dict[str, Any]:
        """Load Yandex service account key. If not found — return empty dict (app runs, synthesis will fail with clear message)."""
        env_path = os.environ.get("YANDEX_KEY_PATH", "").strip()
        for path in [
            self.base_dir / "service_account_key.json",
            self.base_dir.parent / "service_account_key.json",
            Path(env_path) if env_path else None,
        ]:
            if path and path.exists():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        account = json.load(f)
                    # Fix private_key: literal \n or \r\n -> real newlines (PEM requires them)
                    pk = account.get("private_key", "")
                    if pk:
                        if "\\n" in pk or "\\r" in pk:
                            pk = pk.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
                            account["private_key"] = pk
                    env_folder_id = os.environ.get("YANDEX_FOLDER_ID") or os.environ.get("YC_FOLDER_ID")
                    if env_folder_id:
                        account["folder_id"] = env_folder_id
                    if not account.get("folder_id"):
                        raise ValueError(
                            "folder_id не найден. Добавьте в JSON или: export YANDEX_FOLDER_ID=..."
                        )
                    logger.info("Service account loaded successfully")
                    return account
                except json.JSONDecodeError as e:
                    raise ValueError(f"service_account_key.json: неверный JSON ({e})") from e

        logger.warning("service_account_key.json не найден — приложение запустится, синтез недоступен. См. YANDEX_KEY_PROMPT.md")
        return {}

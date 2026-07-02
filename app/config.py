"""
Runtime config via pydantic-settings.

Required env vars (YANDEX_API_KEY, YANDEX_FOLDER_ID) loaded from .env
at the application root. Audio output defaults to MP3 container, matching
what the browser <audio> element can play without extra transcoding.
"""
import shutil
import sys

from pydantic_settings import BaseSettings, SettingsConfigDict

from .runtime_paths import get_app_root

_APP_ROOT = get_app_root()

# In the frozen .exe there is no user-created .env yet on first launch —
# seed it from the bundled .env.example before Settings() reads it below.
if getattr(sys, "frozen", False):
    _env_path = _APP_ROOT / ".env"
    _example_path = _APP_ROOT / ".env.example"
    if not _env_path.exists() and _example_path.exists():
        shutil.copy(_example_path, _env_path)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_APP_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        env_ignore_empty=True,
    )

    yandex_api_key: str = ""
    yandex_folder_id: str = ""
    audio_container: str = "MP3"


# Global TTS char limit used across modules
_TTS_CHAR_LIMIT: int = 180


settings = Settings()

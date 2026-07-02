"""
Runtime config via pydantic-settings.

Required env vars (YANDEX_API_KEY, YANDEX_FOLDER_ID) loaded from .env
at the application root. Audio output defaults to MP3 container, matching
what the browser <audio> element can play without extra transcoding.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict

from .runtime_paths import get_app_root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(get_app_root() / ".env"),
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

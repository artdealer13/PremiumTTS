"""
Runtime config via pydantic-settings.

Required env vars (YANDEX_API_KEY, YANDEX_FOLDER_ID) loaded from .env
at the project root. Audio output defaults to MP3 container, matching
what the browser <audio> element can play without extra transcoding.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        env_ignore_empty=True,
    )

    yandex_api_key: str = ""
    yandex_folder_id: str = ""

    # Sberbank SaluteSpeech API
    sberbank_auth_key: str = ""

    # SpeechKit v3 audio container. MP3 is the only value the browser can
    # consume with a plain <audio> element without re-encoding.
    audio_container: str = "MP3"

    # Disable auto-style/speed selection (use neutral/1.0 like Playground)
    # Set DISABLE_AUTO_QUALITY=true in .env to test quality
    disable_auto_quality: bool = False
    # Disable text preprocessing to test raw Yandex output
    # Set DISABLE_TEXT_PREPROCESSING=true in .env to test quality
    disable_text_preprocessing: bool = False


# Global TTS char limit used across modules
_TTS_CHAR_LIMIT: int = 180


settings = Settings()

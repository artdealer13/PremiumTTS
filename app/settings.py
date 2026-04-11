"""
Centralized configuration using Pydantic Settings.
Reads from .env file and environment variables with validation.
"""

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """
    Centralized application settings with validation.

    Settings are loaded from:
    1. Environment variables (highest priority)
    2. .env file in project root
    3. Default values (lowest priority)

    All settings are validated using Pydantic.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,  # Environment variables are case-insensitive
        extra="ignore",  # Ignore extra fields in .env
    )

    # ============ Application Settings ============

    app_name: str = Field(default="Premium TTS", description="Application name")

    app_version: str = Field(default="2.0.0", description="Application version")

    environment: str = Field(
        default="development", description="Environment: development, production, testing"
    )

    debug: bool = Field(default=False, description="Enable debug mode")

    # ============ Server Settings ============

    host: str = Field(default="0.0.0.0", description="Server host")

    port: int = Field(default=8000, ge=1, le=65535, description="Server port")

    # ============ Logging Settings ============

    log_level: str = Field(
        default="INFO", description="Logging level: DEBUG, INFO, WARNING, ERROR, CRITICAL"
    )

    log_max_bytes: int = Field(
        default=10_485_760,  # 10 MB
        ge=1_000_000,  # At least 1 MB
        description="Maximum log file size in bytes",
    )

    log_backup_count: int = Field(
        default=5, ge=1, le=20, description="Number of backup log files to keep"
    )

    # ============ Yandex Cloud Settings ============

    tts_provider: str = Field(default="yandex", description="TTS provider: yandex, sber or hybrid")

    hybrid_mode: bool = Field(
        default=False,
        description="When True and tts_provider=hybrid, select provider per request type",
    )

    ultra_intensity: str = Field(
        default="medium",
        description="Ultra expressiveness intensity: soft, medium, max",
    )

    yandex_api_key: str = Field(
        default="", description="Yandex Cloud API key (alternative to service account)"
    )

    yandex_folder_id: str = Field(default="", description="Yandex Cloud folder ID")

    yandex_key_path: str = Field(
        default="service_account_key.json", description="Path to service account key file"
    )

    # ============ Sber SaluteSpeech Settings ============

    sber_client_id: str = Field(default="", description="SaluteSpeech OAuth client id")

    sber_client_secret: str = Field(default="", description="SaluteSpeech OAuth client secret")

    sber_scope: str = Field(default="SALUTE_SPEECH_PERS", description="SaluteSpeech OAuth scope")

    sber_oauth_url: str = Field(
        default="https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
        description="SaluteSpeech OAuth token URL",
    )

    sber_tts_url: str = Field(
        default="https://smartspeech.sber.ru/rest/v1/text:synthesize",
        description="SaluteSpeech synthesis URL",
    )

    # ============ Audio Settings ============

    audio_files_dir: str = Field(
        default="audio_files", description="Directory for generated audio files"
    )

    default_format: str = Field(
        default="oggopus", description="Default audio format: oggopus, mp3, lpcm"
    )

    default_sample_rate: str = Field(
        default="48000", description="Default sample rate: 48000, 16000, 8000"
    )

    # ============ Database Settings ============

    database_url: str = Field(
        default="sqlite:///./premium_tts.db", description="Database connection URL"
    )

    # ============ Security Settings ============

    secret_key: str = Field(
        default="development-secret-key-change-in-production",
        min_length=32,
        description="Secret key for signing tokens/sessions",
    )

    cors_origins: str = Field(default="*", description="CORS allowed origins (comma-separated)")

    # ============ Performance Settings ============

    cache_ttl: int = Field(
        default=3600,  # 1 hour
        ge=60,
        description="Cache TTL in seconds",
    )

    request_timeout: float = Field(
        default=60.0, gt=0, description="HTTP request timeout in seconds"
    )

    max_concurrent_requests: int = Field(
        default=10, ge=1, le=100, description="Maximum concurrent API requests"
    )

    # ============ Feature Flags ============

    enable_analytics: bool = Field(default=True, description="Enable usage analytics")

    enable_voice_preview: bool = Field(default=True, description="Enable voice preview feature")

    enable_mixed_language: bool = Field(default=True, description="Enable mixed language detection")

    allow_quality_degradation: bool = Field(
        default=False,
        description="Allow quality fallback degradation (role/ssml/text) in premium synthesis mode",
    )

    # ============ Mixed Detection Thresholds ============

    mixed_segment_limit: int = Field(
        default=100, ge=1, le=1000, description="Maximum number of language segments in mixed mode"
    )

    mixed_min_en_segment_chars: int = Field(
        default=3,
        ge=1,
        le=20,
        description="Minimum EN letters in mixed segment before switching EN voice",
    )

    mixed_min_en_cluster_words: int = Field(
        default=2, ge=1, le=10, description="Minimum non-loan EN words in intra-sentence cluster"
    )

    mixed_min_en_cluster_chars: int = Field(
        default=10,
        ge=3,
        le=64,
        description="Minimum EN letters in intra-sentence cluster for EN switch",
    )

    mixed_dominance_threshold: float = Field(
        default=0.7,
        gt=0,
        lt=1,
        description="Dominance threshold for deciding language in mixed phrases",
    )

    mixed_cyrillic_skeptic_threshold: float = Field(
        default=0.3,
        gt=0,
        lt=1,
        description="If EN detected but Cyrillic ratio is above this, fallback to RU",
    )

    mixed_langdetect_cache_size: int = Field(
        default=1000, ge=10, description="Max cache entries for language detection"
    )

    mixed_langdetect_cache_ttl: int = Field(
        default=3600, ge=30, description="TTL (seconds) for language detection cache"
    )

    # ============ Rate Limiting ============

    rate_limit_enabled: bool = Field(default=False, description="Enable rate limiting")

    rate_limit_requests: int = Field(default=100, ge=1, description="Max requests per time window")

    rate_limit_window: int = Field(
        default=60, ge=1, description="Rate limit time window in seconds"
    )

    # ============ Validators ============

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level is one of the allowed values."""
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        v_upper = v.upper()
        if v_upper not in allowed:
            raise ValueError(f"Log level must be one of {allowed}")
        return v_upper

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        """Validate environment is one of the allowed values."""
        allowed = {"development", "production", "testing"}
        v_lower = v.lower()
        if v_lower not in allowed:
            raise ValueError(f"Environment must be one of {allowed}")
        return v_lower

    @field_validator("tts_provider")
    @classmethod
    def validate_tts_provider(cls, v: str) -> str:
        """Validate TTS provider value."""
        allowed = {"yandex", "sber", "hybrid"}
        v_lower = v.lower()
        if v_lower not in allowed:
            raise ValueError(f"tts_provider must be one of {allowed}")
        return v_lower

    @field_validator("ultra_intensity")
    @classmethod
    def validate_ultra_intensity(cls, v: str) -> str:
        """Validate ultra expressiveness intensity value."""
        allowed = {"soft", "medium", "max"}
        v_lower = v.lower()
        if v_lower not in allowed:
            raise ValueError(f"ultra_intensity must be one of {allowed}")
        return v_lower

    @field_validator("default_format")
    @classmethod
    def validate_format(cls, v: str) -> str:
        """Validate audio format is supported."""
        allowed = {"lpcm", "oggopus", "mp3"}
        v_lower = v.lower()
        if v_lower not in allowed:
            raise ValueError(f"Audio format must be one of {allowed}")
        return v_lower

    @field_validator("default_sample_rate")
    @classmethod
    def validate_sample_rate(cls, v: str) -> str:
        """Validate sample rate is supported."""
        allowed = {"48000", "16000", "8000"}
        if v not in allowed:
            raise ValueError(f"Sample rate must be one of {allowed}")
        return v

    @field_validator("mixed_cyrillic_skeptic_threshold")
    @classmethod
    def validate_mixed_thresholds(cls, v: float, info) -> float:
        """Ensure mixed detection thresholds are consistent."""
        dominance = info.data.get("mixed_dominance_threshold")
        if dominance is not None and v >= dominance:
            raise ValueError(
                "mixed_cyrillic_skeptic_threshold must be less than mixed_dominance_threshold"
            )
        return v

    # ============ Helper Methods ============

    def get_cors_origins_list(self) -> list[str]:
        """Get CORS origins as a list."""
        if self.cors_origins == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",")]

    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "production"

    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == "development"


# Singleton instance
settings = AppSettings()


# Convenience function for tests
def get_settings() -> AppSettings:
    """
    Get application settings.

    This function can be overridden in tests to provide mock settings.
    """
    return settings

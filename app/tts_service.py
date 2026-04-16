"""
TTS Service — тонкий HTTP-слой.
Маршруты, парсинг Form, вызов конвейера синтеза, маппинг исключений в HTTP.
Вся бизнес-логика — в app.synthesis.SynthesisPipeline.
"""

from contextlib import asynccontextmanager
import os
import tempfile
import time
from pathlib import Path
from typing import Generator, Iterable, Tuple

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from asgi_correlation_id import CorrelationIdMiddleware, correlation_id

from loguru import logger

from .config import Config
from .settings import settings
from .database import (
    init_database,
    async_log_synthesis,
)
from .language_detector import LanguageDetector
from .voice_manager import VoiceManager
from .audio_processor import AudioProcessor
from .synthesis import SynthesisPipeline
from .routes_synth import register_synth_routes
from .routes_static import register_static_routes
from .tts_providers import TTSProvider, YandexProvider
from . import yandex_client as yandex_client_module
from .middleware.auth import APIKeyMiddleware
from .middleware.rate_limit import (
    RateLimitExceeded,
    SlowAPIMiddleware,
    _rate_limit_exceeded_handler,
    limiter,
)


class TTSService:
    """HTTP-слой: маршруты + вызов конвейера синтеза."""

    _ALLOWED_AUDIO_SUFFIXES = {".mp3", ".ogg", ".wav"}
    _TEMP_AUDIO_PREFIX = "premiumtts_"

    @staticmethod
    def _log_startup_banner() -> None:
        sep = "=" * 60
        logger.info(sep)
        logger.info(f"PremiumTTS started | PID {os.getpid()}")
        logger.info(sep)

    @staticmethod
    def _elapsed_ms(start_time: float) -> int:
        """Compute elapsed milliseconds from monotonic start timestamp."""
        return int((time.time() - start_time) * 1000)

    def resolve_provider_for_text(self, text: str) -> tuple[str, TTSProvider]:
        _ = text
        return "yandex", self.yandex_client

    async def _log_synthesis_error(
        self,
        user_id: int,
        text: str,
        start_time: float,
        error_message: str,
    ) -> None:
        """Persist standardized synthesis error log entry."""
        await async_log_synthesis(
            user_id=user_id,
            text_length=len(text),
            processing_time_ms=self._elapsed_ms(start_time),
            status="error",
            error_message=error_message,
        )

    def __init__(self):
        self.base_dir = Path(__file__).parent.parent
        self.config = Config(self.base_dir)
        init_database()

        self.voice_manager = VoiceManager()

        # Phase 3: YandexProvider is primary, with fallback to legacy YandexClient
        if settings.use_new_yandex_provider:
            self.yandex_client = YandexProvider(self.config.service_account)
            logger.info(
                "TTS provider: YandexProvider (Phase 2+, with IAM token caching and circuit breaker)"
            )
        else:
            # Fallback to legacy YandexClient for backward compatibility
            client_cls = (
                yandex_client_module.YandexClient
                if self.config.service_account or settings.yandex_api_key
                else yandex_client_module.NoKeyYandexClient
            )
            self.yandex_client = (
                client_cls(self.config.service_account or {"folder_id": settings.yandex_folder_id})
                if client_cls is yandex_client_module.YandexClient
                else client_cls()
            )
            logger.info(
                "TTS provider: Legacy YandexClient (fallback mode, use_new_yandex_provider=False)"
            )

        self.audio_processor = AudioProcessor()
        self.language_detector = LanguageDetector()
        self.pipeline = SynthesisPipeline(
            yandex_client=self.yandex_client,
            audio_processor=self.audio_processor,
            voice_manager=self.voice_manager,
            language_detector=self.language_detector,
            audio_dir=self.config.audio_dir,
            folder_id=(self.config.service_account or {}).get("folder_id", "")
            or settings.yandex_folder_id,
        )

        yandex_client = self.yandex_client

        @asynccontextmanager
        async def lifespan(app):
            self.config._setup_loguru()
            self._log_startup_banner()
            auth_mode = (
                "YANDEX_API_KEY"
                if settings.yandex_api_key
                else "YANDEX_IAM (service_account_key.json)"
            )
            logger.info(
                "TTS provider config: provider=yandex | auth_mode={}",
                auth_mode,
            )
            bootstrap_history_index = getattr(app.state, "bootstrap_history_index", None)
            if callable(bootstrap_history_index):
                await bootstrap_history_index()
            yield
            await yandex_client.close()

        self.app = FastAPI(
            title="MAgNOlia TTS",
            version="2.0.0",
            description="Professional multilingual TTS",
            lifespan=lifespan,
        )
        self.app.state.limiter = limiter
        self.app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
        self._setup_app()

    def _setup_app(self):
        self.app.add_middleware(SlowAPIMiddleware)
        self.app.add_middleware(APIKeyMiddleware)
        self.app.add_middleware(CorrelationIdMiddleware, header_name="X-Correlation-ID")
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        @self.app.middleware("http")
        async def log_request_id(request, call_next):
            request_id = correlation_id.get() or "no-id"
            with logger.contextualize(request_id=request_id):
                response = await call_next(request)
            return response

        self.app.mount("/static", StaticFiles(directory=str(self.config.static_dir)), name="static")
        self.app.mount("/audio", StaticFiles(directory=str(self.config.audio_dir)), name="audio")
        self._setup_routes()

    def _iter_safe_audio_files(self) -> Generator[Path, None, None]:
        """Yield regular audio files from configured audio directory only."""
        base_dir = self.config.audio_dir.resolve()
        for file_path in self.config.audio_dir.iterdir():
            resolved = file_path.resolve()
            if resolved.parent != base_dir:
                continue
            if file_path.is_symlink() or not file_path.is_file():
                continue
            if file_path.suffix.lower() not in self._ALLOWED_AUDIO_SUFFIXES:
                continue
            yield file_path

    def _iter_safe_temp_audio_files(self) -> Generator[Path, None, None]:
        """Yield managed temp audio files from OS temp dir only."""
        temp_dir = Path(tempfile.gettempdir()).resolve()
        pattern = f"{self._TEMP_AUDIO_PREFIX}*"

        for file_path in temp_dir.glob(pattern):
            resolved = file_path.resolve()
            if resolved.parent != temp_dir:
                continue
            if file_path.is_symlink() or not file_path.is_file():
                continue
            if file_path.suffix.lower() not in self._ALLOWED_AUDIO_SUFFIXES:
                continue
            yield file_path

    @staticmethod
    def _delete_file_batch(file_paths: Iterable[Path]) -> Tuple[int, int]:
        """Delete a batch of files and return (count, total_size)"""
        deleted_count = 0
        deleted_size = 0
        errors: list[str] = []

        for file_path in file_paths:
            try:
                file_size = file_path.stat().st_size
                file_path.unlink()
                deleted_count += 1
                deleted_size += file_size
            except FileNotFoundError:
                # already gone — нормально
                continue
            except OSError as e:
                errors.append(f"{file_path.name}: {e}")

        if deleted_count > 0:
            logger.info(f"Cache cleanup: removed {deleted_count} file(s)")
        if errors:
            logger.warning(f"Cache cleanup errors ({len(errors)}): {errors[:3]}")

        return deleted_count, deleted_size

    def _setup_routes(self):
        register_static_routes(self.app, self)
        register_synth_routes(self.app, self)

        # Health check endpoint
        @self.app.get("/health")
        async def health_check():
            """Health check endpoint - validates API credentials are configured."""
            from .settings import settings

            has_api_key = bool(settings.yandex_api_key)
            has_service_account = self.config.service_account is not None

            if not has_api_key and not has_service_account:
                return {
                    "status": "degraded",
                    "message": "No Yandex credentials configured - synthesis will fail",
                    "solution": "Run ./start_premium.sh or add service_account_key.json",
                }

            return {
                "status": "ok",
                "auth_method": "api_key" if has_api_key else "service_account",
                "version": "2.0.0",
            }

    def run(self, host: str = "0.0.0.0", port: int = 8084, reload: bool = False):
        import uvicorn

        uvicorn.run(self.app, host=host, port=port, reload=reload)


service = TTSService()
app = service.app

if __name__ == "__main__":
    service.run(port=8084, reload=True)

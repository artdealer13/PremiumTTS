"""
TTS Service — тонкий HTTP-слой.
Маршруты, парсинг Form, вызов конвейера синтеза, маппинг исключений в HTTP.
Вся бизнес-логика — в app.synthesis.SynthesisPipeline.
"""

import asyncio
from contextlib import asynccontextmanager
import os
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Generator, Iterable, Dict, Tuple

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Form, Query, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from loguru import logger

from .config import Config
from .settings import settings
from .database import (
    init_database,
    async_get_or_create_user,
    async_save_audio_file,
    async_log_synthesis,
    async_get_user_files,
    async_get_user_stats,
)
from .exceptions import TTSAppError, ValidationError
from .language_detector import LanguageDetector
from .voice_manager import VoiceManager
from .yandex_client import YandexClient, NoKeyYandexClient
from .audio_processor import AudioProcessor
from .synthesis import SynthesisPipeline


class TTSService:
    """HTTP-слой: маршруты + вызов конвейера синтеза."""

    _ALLOWED_AUDIO_SUFFIXES = {".mp3", ".ogg", ".wav"}
    _TEMP_AUDIO_PREFIX = "premiumtts_"

    @staticmethod
    def _error_detail(status: int, message: str) -> Dict[str, str]:
        """Map HTTP status to structured error response."""
        code_map = {
            400: "VALIDATION_ERROR",
            401: "YANDEX_AUTH",
            429: "YANDEX_RATE_LIMIT",
            500: "SYNTHESIS_INTERNAL",
            502: "YANDEX_UPSTREAM",
            503: "YANDEX_UNAVAILABLE",
            504: "YANDEX_TIMEOUT",
        }
        return {"code": code_map.get(status, "SYNTHESIS_ERROR"), "message": message}

    @staticmethod
    def _normalize_output_type(output_type: Optional[str]) -> str:
        """Normalize requested output type to supported domain values."""
        value = (output_type or "combined").strip().lower()
        return value if value in {"combined", "separate"} else "combined"

    def __init__(self):
        self.base_dir = Path(__file__).parent.parent
        self.config = Config(self.base_dir)
        init_database()

        self.voice_manager = VoiceManager()

        api_key = settings.yandex_api_key
        self.yandex_client = (
            YandexClient(
                self.config.service_account or {"folder_id": settings.yandex_folder_id}
            )
            if self.config.service_account or api_key
            else NoKeyYandexClient()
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
            auth_mode = "YANDEX_API_KEY" if api_key else "IAM (service_account_key.json)"
            logger.info(f"Auth mode: {auth_mode}")
            yield
            await yandex_client.close()

        self.app = FastAPI(
            title="MAgNOlia TTS",
            version="2.0.0",
            description="Professional multilingual TTS",
            lifespan=lifespan,
        )
        self._setup_app()

    def _setup_app(self):
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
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

        for file_path in file_paths:
            try:
                file_size = file_path.stat().st_size
                file_path.unlink()
                deleted_count += 1
                deleted_size += file_size
                logger.info(f"Deleted {file_path}")
            except FileNotFoundError:
                logger.debug(f"File already deleted: {file_path}")
            except OSError as e:
                logger.warning(f"Failed to delete {file_path}: {e}")

        return deleted_count, deleted_size

    def _setup_routes(self):
        @self.app.get("/", response_class=HTMLResponse)
        async def root():
            try:
                with open(
                    self.config.templates_dir / "premium_index.html", "r", encoding="utf-8"
                ) as f:
                    return HTMLResponse(
                        content=f.read(),
                        headers={
                            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                            "Pragma": "no-cache",
                            "Expires": "0",
                        },
                    )
            except (FileNotFoundError, OSError) as e:
                logger.error(f"Error loading template: {e}")
                raise HTTPException(status_code=500, detail="Error loading interface")

        @self.app.get("/manifest.webmanifest")
        async def manifest():
            manifest_path = self.config.static_dir / "manifest.webmanifest"
            if not manifest_path.exists():
                raise HTTPException(status_code=404, detail="Manifest not found")
            return FileResponse(
                path=str(manifest_path),
                media_type="application/manifest+json",
                headers={"Cache-Control": "no-cache"},
            )

        @self.app.get("/sw.js")
        async def service_worker():
            sw_path = self.config.static_dir / "sw.js"
            if not sw_path.exists():
                raise HTTPException(status_code=404, detail="Service worker not found")
            return FileResponse(
                path=str(sw_path),
                media_type="application/javascript",
                headers={"Cache-Control": "no-cache"},
            )

        @self.app.get("/offline.html", response_class=HTMLResponse)
        async def offline_page():
            offline_template = self.config.templates_dir / "offline.html"
            try:
                with open(offline_template, "r", encoding="utf-8") as f:
                    return HTMLResponse(content=f.read())
            except (FileNotFoundError, OSError):
                return HTMLResponse(
                    content="<h1>Offline</h1><p>Сервис временно недоступен.</p>",
                    status_code=200,
                )

        @self.app.get("/demo/highlight", response_class=HTMLResponse)
        async def highlight_demo():
            """Demo page for highlight player (killer feature)"""
            try:
                with open(
                    self.config.templates_dir / "highlight_demo.html", "r", encoding="utf-8"
                ) as f:
                    return HTMLResponse(content=f.read())
            except (FileNotFoundError, OSError) as e:
                logger.error(f"Error loading highlight demo template: {e}")
                raise HTTPException(status_code=500, detail="Error loading demo")

        @self.app.post("/synthesize_premium")
        async def synthesize(
            background_tasks: BackgroundTasks,
            request: Request,
            text: str = Form(...),
            voice: str = Form("oksana"),
            format: str = Form("mp3"),
            sampleRate: str = Form("48000"),
            fileName: Optional[str] = Form(None),
            language: str = Form("ru-RU"),
            primaryLanguage: str = Form("ru-RU"),
            outputType: str = Form("combined"),
            voiceRu: Optional[str] = Form(None),
            voiceEn: Optional[str] = Form(None),
            speed: str = Form("1.0"),
            emotion: str = Form("neutral"),
        ):
            session_id = request.cookies.get("session_id") or str(uuid.uuid4())
            user_id = await async_get_or_create_user(session_id)
            start_time = time.time()

            voice_ru = voiceRu or voice
            voice_en = voiceEn if (voiceEn and language == "mixed") else voice_ru
            output_type = self._normalize_output_type(outputType)
            logger.info(
                f"Synthesis: lang={language}, voice={voice}, voice_ru={voice_ru}, voice_en={voice_en}, speed={speed}, emotion={emotion}, output_type={output_type}"
            )

            try:
                output_path, filename, timed_segments = await self.pipeline.run(
                    text=text,
                    voice=voice,
                    voice_ru=voice_ru,
                    voice_en=voice_en,
                    format=format,
                    sample_rate=sampleRate,
                    language=language,
                    speed=speed,
                    emotion=emotion,
                )

                processing_time_ms = int((time.time() - start_time) * 1000)
                file_size = output_path.stat().st_size

                background_tasks.add_task(
                    async_save_audio_file,
                    user_id=user_id,
                    filename=filename,
                    text_preview=text,
                    voice=voice,
                    language=language,
                    format=format,
                    output_type=output_type,
                    file_size=file_size,
                )
                background_tasks.add_task(
                    async_log_synthesis,
                    user_id=user_id,
                    text_length=len(text),
                    processing_time_ms=processing_time_ms,
                    status="success",
                )

                media_type = (
                    "audio/mpeg"
                    if format == "mp3"
                    else ("audio/wav" if format == "lpcm" else "audio/ogg")
                )
                resp = FileResponse(path=str(output_path), filename=filename, media_type=media_type)
                resp.headers["x-output-type"] = output_type
                resp.headers["x-saved-files-count"] = "1"
                resp.set_cookie("session_id", session_id, max_age=31536000)
                return resp

            except ValidationError as e:
                raise HTTPException(status_code=400, detail=self._error_detail(400, e.user_message))

            except TTSAppError as e:
                processing_time_ms = int((time.time() - start_time) * 1000)
                user_error_message = getattr(e, "user_message", str(e))
                await async_log_synthesis(
                    user_id=user_id,
                    text_length=len(text),
                    processing_time_ms=processing_time_ms,
                    status="error",
                    error_message=user_error_message,
                )
                raise HTTPException(
                    status_code=e.http_status,
                    detail=self._error_detail(e.http_status, e.user_message),
                )

            except httpx.TimeoutException:
                processing_time_ms = int((time.time() - start_time) * 1000)
                await async_log_synthesis(
                    user_id=user_id,
                    text_length=len(text),
                    processing_time_ms=processing_time_ms,
                    status="error",
                    error_message="timeout",
                )
                raise HTTPException(
                    status_code=504,
                    detail=self._error_detail(
                        504,
                        "Превышено время ожидания ответа от Yandex API. Попробуйте уменьшить размер текста или повторить запрос.",
                    ),
                )

            except (OSError, IOError) as e:
                error_msg = f"Filesystem error: {e}"
                logger.error(error_msg, exc_info=True)
                processing_time_ms = int((time.time() - start_time) * 1000)
                await async_log_synthesis(
                    user_id=user_id,
                    text_length=len(text),
                    processing_time_ms=processing_time_ms,
                    status="error",
                    error_message="filesystem",
                )
                raise HTTPException(
                    status_code=500,
                    detail=self._error_detail(
                        500,
                        "Ошибка сохранения аудио. Проверьте доступ к диску.",
                    ),
                )

            except (ValueError, RuntimeError, OSError) as e:
                error_msg = str(e)
                logger.error(f"Unexpected synthesis error: {error_msg}", exc_info=True)
                processing_time_ms = int((time.time() - start_time) * 1000)
                await async_log_synthesis(
                    user_id=user_id,
                    text_length=len(text),
                    processing_time_ms=processing_time_ms,
                    status="error",
                    error_message=error_msg,
                )
                if "Нет ключа" in error_msg or "service_account_key" in error_msg:
                    raise HTTPException(
                        status_code=503,
                        detail=_error_detail(
                            503,
                            "Нет ключа Yandex. Добавьте service_account_key.json. Инструкция: YANDEX_KEY_PROMPT.md (скопируй промпт в Yandex GPT / ChatGPT).",
                        ),
                    )
                # 401 / Unauthorized — права или ключ. Подробно: YANDEX_SETUP.md
                err_lower = error_msg.lower()
                if (
                    "401" in error_msg
                    or "unauthorized" in err_lower
                    or "permissiondenied" in err_lower
                    or "iam token" in error_msg
                    or "authentication" in err_lower
                ):
                    raise HTTPException(
                        status_code=401,
                        detail=_error_detail(
                            401,
                            "401 Unauthorized. Проверьте service_account_key.json, folder_id и роль «Пользователь SpeechKit» в каталоге. Подробно: YANDEX_SETUP.md",
                        ),
                    )
                raise HTTPException(
                    status_code=500,
                    detail=_error_detail(500, f"Ошибка синтеза речи: {error_msg}"),
                )

        @self.app.post("/synthesize_v2")
        async def synthesize_v2(
            background_tasks: BackgroundTasks,
            request: Request,
            text: str = Form(...),
            voice: str = Form("oksana"),
            format: str = Form("mp3"),
            sampleRate: str = Form("48000"),
            language: str = Form("ru-RU"),
            voiceRu: Optional[str] = Form(None),
            voiceEn: Optional[str] = Form(None),
            speed: str = Form("1.0"),
            emotion: str = Form("neutral"),
        ):
            """
            Synthesize text and return JSON with file URL and segment timings.
            Response: {status, file_url, file_name, segments: [{text, language, start_ms, end_ms}]}
            """
            session_id = request.cookies.get("session_id") or str(uuid.uuid4())
            user_id = await async_get_or_create_user(session_id)
            start_time = time.time()

            voice_ru = voiceRu or voice
            voice_en = voiceEn if (voiceEn and language == "mixed") else voice_ru
            output_type = "combined"

            try:
                output_path, filename, timed_segments = await self.pipeline.run(
                    text=text,
                    voice=voice,
                    voice_ru=voice_ru,
                    voice_en=voice_en,
                    format=format,
                    sample_rate=sampleRate,
                    language=language,
                    speed=speed,
                    emotion=emotion,
                )

                processing_time_ms = int((time.time() - start_time) * 1000)
                file_size = output_path.stat().st_size

                background_tasks.add_task(
                    async_save_audio_file,
                    user_id=user_id,
                    filename=filename,
                    text_preview=text,
                    voice=voice,
                    language=language,
                    format=format,
                    output_type=output_type,
                    file_size=file_size,
                )
                background_tasks.add_task(
                    async_log_synthesis,
                    user_id=user_id,
                    text_length=len(text),
                    processing_time_ms=processing_time_ms,
                    status="success",
                )

                response = {
                    "status": "success",
                    "file_url": f"/audio/{filename}",
                    "file_name": filename,
                    "output_type": output_type,
                    "segments": timed_segments,
                    "alignment_map": self.pipeline._compute_word_alignment(timed_segments),
                    "processing_time_ms": processing_time_ms,
                }
                resp = JSONResponse(content=response)
                resp.set_cookie("session_id", session_id, max_age=31536000)
                return resp

            except ValidationError as e:
                raise HTTPException(
                    status_code=400,
                    detail=self._error_detail(400, e.user_message),
                )

            except TTSAppError as e:
                processing_time_ms = int((time.time() - start_time) * 1000)
                await async_log_synthesis(
                    user_id=user_id,
                    text_length=len(text),
                    processing_time_ms=processing_time_ms,
                    status="error",
                    error_message=e.user_message,
                )
                raise HTTPException(
                    status_code=e.http_status,
                    detail=self._error_detail(e.http_status, e.user_message),
                )

            except (ValueError, RuntimeError, OSError) as e:
                logger.error(f"synthesize_v2 unexpected error: {e}", exc_info=True)
                raise HTTPException(
                    status_code=500,
                    detail=self._error_detail(500, "Internal server error"),
                )

        @self.app.get("/api/voice-preview/{voice_id}")
        async def voice_preview(voice_id: str, language: str = Query("ru-RU")):
            """Generate a short voice preview (5-second sample)"""
            try:
                if language not in ("ru-RU", "en-US"):
                    raise HTTPException(
                        status_code=400,
                        detail="Unsupported language for preview. Use ru-RU or en-US.",
                    )

                normalized_voice = self.voice_manager.get_voice_for_language(voice_id, language)

                # Sample texts for different languages
                preview_texts = {
                    "ru-RU": "Привет! Это образец моего голоса. Как вам звучание?",
                    "en-US": "Hello! This is a sample of my voice. How do you like it?",
                }

                sample_text = preview_texts.get(language, preview_texts["ru-RU"])

                # Synthesize short sample with proper parameters
                output_path, _, _ = await self.pipeline.run(
                    text=sample_text,
                    voice=normalized_voice,
                    voice_ru=normalized_voice,  # Use same voice for both languages in preview
                    voice_en=normalized_voice,
                    format="mp3",
                    sample_rate="48000",
                    language=language,
                    speed="1.0",
                    emotion="neutral",
                )

                # Return audio file
                return FileResponse(
                    path=str(output_path),
                    filename=f"preview_{normalized_voice}.mp3",
                    media_type="audio/mpeg",
                    headers={"Cache-Control": "public, max-age=3600"},  # Cache for 1 hour
                )

            except HTTPException:
                raise
            except TTSAppError as e:
                logger.warning(f"Voice preview known error for {voice_id}: {e.user_message}")
                raise HTTPException(status_code=e.http_status, detail=e.user_message)
            except (OSError, IOError) as e:
                logger.error(f"Filesystem error in voice preview {voice_id}: {e}")
                raise HTTPException(
                    status_code=500, detail="Ошибка файловой системы при генерации превью."
                )
            except (ValueError, RuntimeError) as e:
                logger.error(f"Unexpected voice preview error for {voice_id}: {e}", exc_info=True)
                raise HTTPException(
                    status_code=500, detail="Не удалось создать превью голоса."
                )

        @self.app.get("/files")
        async def get_files():
            try:
                files = []
                for file_path in self._iter_safe_audio_files():
                    stat = file_path.stat()
                    files.append(
                        {
                            "name": file_path.name,
                            "size": f"{stat.st_size / 1024 / 1024:.1f} MB",
                            "time": datetime.fromtimestamp(stat.st_mtime).strftime(
                                "%Y-%m-%d %H:%M:%S"
                            ),
                        }
                    )
                files.sort(key=lambda x: x["time"], reverse=True)
                return files
            except OSError as e:
                logger.error(f"Error getting files: {e}")
                return []

        @self.app.delete("/files/cleanup")
        async def cleanup_files(
            days: int = Query(7, ge=1, le=365), delete_all: bool = Query(False)
        ):
            try:
                now = datetime.now().timestamp()

                def _is_expired(file_path: Path) -> bool:
                    if delete_all:
                        return True
                    file_age_days = (now - file_path.stat().st_mtime) / 86400
                    return file_age_days > days

                audio_candidates = [p for p in self._iter_safe_audio_files() if _is_expired(p)]
                temp_candidates = [p for p in self._iter_safe_temp_audio_files() if _is_expired(p)]

                deleted_audio_count, deleted_audio_size = self._delete_file_batch(audio_candidates)
                deleted_temp_count, deleted_temp_size = self._delete_file_batch(temp_candidates)

                deleted_count = deleted_audio_count + deleted_temp_count
                deleted_size = deleted_audio_size + deleted_temp_size

                return {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "deleted_audio_count": deleted_audio_count,
                    "deleted_temp_count": deleted_temp_count,
                    "deleted_size_mb": f"{deleted_size / 1024 / 1024:.1f}",
                    "message": f"Удалено {deleted_count} файлов ({deleted_size / 1024 / 1024:.1f} MB)",
                }
            except OSError as e:
                logger.error(f"Error cleaning up files: {e}")
                raise HTTPException(status_code=500, detail=f"Ошибка очистки: {str(e)}")

        @self.app.delete("/files/all")
        async def delete_all_files():
            try:
                audio_candidates = list(self._iter_safe_audio_files())
                temp_candidates = list(self._iter_safe_temp_audio_files())

                deleted_audio_count, deleted_audio_size = self._delete_file_batch(audio_candidates)
                deleted_temp_count, deleted_temp_size = self._delete_file_batch(temp_candidates)

                deleted_count = deleted_audio_count + deleted_temp_count
                deleted_size = deleted_audio_size + deleted_temp_size

                return {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "deleted_audio_count": deleted_audio_count,
                    "deleted_temp_count": deleted_temp_count,
                    "deleted_size_mb": f"{deleted_size / 1024 / 1024:.1f}",
                    "message": f"Удалено {deleted_count} файлов ({deleted_size / 1024 / 1024:.1f} MB)",
                }
            except OSError as e:
                logger.error(f"Error deleting all files: {e}")
                raise HTTPException(status_code=500, detail=f"Ошибка удаления: {str(e)}")

        @self.app.get("/voices")
        async def get_voices():
            return {
                "status": "success",
                "voices": self.voice_manager.get_voice_definitions(),
                "supported_formats": ["mp3", "oggopus", "lpcm"],
                "sample_rates": [8000, 16000, 48000],
                "features": ["mixed_language", "tts_voices", "batch_processing"],
            }

        @self.app.get("/api/history")
        async def get_history(request: Request):
            session_id = request.cookies.get("session_id")
            if not session_id:
                return {"files": []}
            user_id = await async_get_or_create_user(session_id)
            files = await async_get_user_files(user_id)
            return {"files": files}

        @self.app.get("/api/stats")
        async def get_stats(request: Request):
            session_id = request.cookies.get("session_id")
            if not session_id:
                return {"stats": {}}
            user_id = await async_get_or_create_user(session_id)
            stats = await async_get_user_stats(user_id)
            return {"stats": stats}

    def run(self, host: str = "0.0.0.0", port: int = 8084, reload: bool = False):
        import uvicorn

        uvicorn.run(self.app, host=host, port=port, reload=reload)


service = TTSService()
app = service.app

if __name__ == "__main__":
    service.run(port=8084, reload=True)

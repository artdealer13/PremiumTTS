"""
TTS Service — тонкий HTTP-слой.
Маршруты, парсинг Form, вызов конвейера синтеза, маппинг исключений в HTTP.
Вся бизнес-логика — в app.synthesis.SynthesisPipeline.
"""
import asyncio
from contextlib import asynccontextmanager
import logging
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException, Form, Query, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from .config import Config
from .database import (
    init_database,
    get_or_create_user,
    save_audio_file,
    log_synthesis,
    get_user_files,
    get_user_stats,
)
from .exceptions import TTSAppError, ValidationError
from .language_detector import LanguageDetector
from .voice_manager import VoiceManager
from .yandex_client import YandexClient, NoKeyYandexClient
from .audio_processor import AudioProcessor
from .synthesis import SynthesisPipeline

logger = logging.getLogger(__name__)


class TTSService:
    """HTTP-слой: маршруты + вызов конвейера синтеза."""

    def __init__(self):
        self.base_dir = Path(__file__).parent.parent
        self.config = Config(self.base_dir)
        init_database()

        self.voice_manager = VoiceManager()
        import os
        api_key = os.environ.get("YANDEX_API_KEY", "").strip()
        self.yandex_client = (
            YandexClient(self.config.service_account or {"folder_id": os.environ.get("YANDEX_FOLDER_ID", "")})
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
            folder_id=(self.config.service_account or {}).get("folder_id", "") or os.environ.get("YANDEX_FOLDER_ID", ""),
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

    def _setup_routes(self):
        @self.app.get("/", response_class=HTMLResponse)
        async def root():
            try:
                with open(self.config.templates_dir / "premium_index.html", "r", encoding="utf-8") as f:
                    return HTMLResponse(content=f.read())
            except Exception as e:
                logger.error(f"Error loading template: {e}")
                raise HTTPException(status_code=500, detail="Error loading interface")

        @self.app.post("/synthesize_premium")
        async def synthesize(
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
        ):
            loop = asyncio.get_running_loop()
            session_id = request.cookies.get("session_id") or str(uuid.uuid4())
            user_id = await loop.run_in_executor(None, lambda: get_or_create_user(session_id))
            start_time = time.time()

            voice_ru = voiceRu or voice
            voice_en = voiceEn if (voiceEn and language == "mixed") else voice_ru
            logger.info(f"Synthesis: lang={language}, voice={voice}, voice_ru={voice_ru}, voice_en={voice_en}")

            try:
                output_path, filename = await self.pipeline.run(
                    text=text,
                    voice=voice,
                    voice_ru=voice_ru,
                    voice_en=voice_en,
                    format=format,
                    sample_rate=sampleRate,
                    language=language,
                )

                processing_time_ms = int((time.time() - start_time) * 1000)
                file_size = output_path.stat().st_size

                await loop.run_in_executor(
                    None,
                    lambda: save_audio_file(
                        user_id=user_id,
                        filename=filename,
                        text_preview=text,
                        voice=voice,
                        language=language,
                        format=format,
                        file_size=file_size,
                    ),
                )
                await loop.run_in_executor(
                    None,
                    lambda: log_synthesis(
                        user_id=user_id,
                        text_length=len(text),
                        processing_time_ms=processing_time_ms,
                        status="success",
                    ),
                )

                media_type = "audio/mpeg" if format == "mp3" else ("audio/wav" if format == "lpcm" else "audio/ogg")
                resp = FileResponse(path=str(output_path), filename=filename, media_type=media_type)
                resp.set_cookie("session_id", session_id, max_age=31536000)
                return resp

            except ValidationError as e:
                raise HTTPException(status_code=400, detail=e.user_message)

            except TTSAppError as e:
                processing_time_ms = int((time.time() - start_time) * 1000)
                await loop.run_in_executor(
                    None,
                    lambda: log_synthesis(
                        user_id=user_id,
                        text_length=len(text),
                        processing_time_ms=processing_time_ms,
                        status="error",
                        error_message=getattr(e, "user_message", str(e)),
                    ),
                )
                raise HTTPException(status_code=e.http_status, detail=e.user_message)

            except httpx.TimeoutException:
                processing_time_ms = int((time.time() - start_time) * 1000)
                await loop.run_in_executor(
                    None,
                    lambda: log_synthesis(
                        user_id=user_id,
                        text_length=len(text),
                        processing_time_ms=processing_time_ms,
                        status="error",
                        error_message="timeout",
                    ),
                )
                raise HTTPException(
                    status_code=504,
                    detail="Превышено время ожидания ответа от Yandex API. Попробуйте уменьшить размер текста или повторить запрос.",
                )

            except Exception as e:
                error_msg = str(e)
                logger.error(f"Synthesis error: {error_msg}", exc_info=True)
                processing_time_ms = int((time.time() - start_time) * 1000)
                await loop.run_in_executor(
                    None,
                    lambda: log_synthesis(
                        user_id=user_id,
                        text_length=len(text),
                        processing_time_ms=processing_time_ms,
                        status="error",
                        error_message=error_msg,
                    ),
                )
                if "Нет ключа" in error_msg or "service_account_key" in error_msg:
                    raise HTTPException(
                        status_code=503,
                        detail="Нет ключа Yandex. Добавьте service_account_key.json. Инструкция: YANDEX_KEY_PROMPT.md (скопируй промпт в Yandex GPT / ChatGPT).",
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
                        detail="401 Unauthorized. Проверьте service_account_key.json, folder_id и роль «Пользователь SpeechKit» в каталоге. Подробно: YANDEX_SETUP.md",
                    )
                raise HTTPException(status_code=500, detail=f"Ошибка синтеза речи: {error_msg}")

        @self.app.get("/reader", response_class=HTMLResponse)
        async def book_reader():
            """Interactive book reader page"""
            try:
                with open(self.config.templates_dir / "book_reader.html", "r", encoding="utf-8") as f:
                    return HTMLResponse(content=f.read())
            except Exception as e:
                logger.error(f"Error loading book reader template: {e}")
                raise HTTPException(status_code=500, detail="Error loading book reader interface")

        @self.app.post("/book/prepare")
        async def prepare_book(
            request: Request,
            text: str = Form(...),
            language: str = Form("ru-RU"),
            voice: str = Form("oksana"),
            speed: str = Form("1.0"),
        ):
            """Prepare book text for interactive reading with synchronized audio"""
            from .book_reader import BookReader
            
            loop = asyncio.get_running_loop()
            session_id = request.cookies.get("session_id") or str(uuid.uuid4())
            user_id = await loop.run_in_executor(None, lambda: get_or_create_user(session_id))
            start_time = time.time()
            
            try:
                # Initialize book reader
                book_reader = BookReader(
                    yandex_client=self.yandex_client,
                    audio_processor=self.audio_processor,
                    voice_manager=self.voice_manager,
                    language_detector=self.language_detector,
                    audio_dir=self.config.audio_dir,
                    folder_id=(self.config.service_account or {}).get("folder_id", "") or os.environ.get("YANDEX_FOLDER_ID", ""),
                )
                
                # Prepare book reading
                result = await book_reader.prepare_book_reading(
                    text=text,
                    language=language,
                    voice=voice,
                )
                
                processing_time_ms = int((time.time() - start_time) * 1000)
                
                # Log synthesis for statistics
                await loop.run_in_executor(
                    None,
                    lambda: log_synthesis(
                        user_id=user_id,
                        text_length=len(text),
                        processing_time_ms=processing_time_ms,
                        status="success",
                    ),
                )
                
                logger.info(f"Book prepared: {result['metadata']['sentence_count']} sentences, "
                           f"{result['metadata']['estimated_duration']:.1f}s, "
                           f"processing time: {processing_time_ms}ms")
                
                return result
                
            except ValidationError as e:
                raise HTTPException(status_code=400, detail=e.user_message)
                
            except TTSAppError as e:
                processing_time_ms = int((time.time() - start_time) * 1000)
                await loop.run_in_executor(
                    None,
                    lambda: log_synthesis(
                        user_id=user_id,
                        text_length=len(text),
                        processing_time_ms=processing_time_ms,
                        status="error",
                        error_message=getattr(e, "user_message", str(e)),
                    ),
                )
                raise HTTPException(status_code=e.http_status, detail=e.user_message)
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"Book preparation error: {error_msg}", exc_info=True)
                processing_time_ms = int((time.time() - start_time) * 1000)
                await loop.run_in_executor(
                    None,
                    lambda: log_synthesis(
                        user_id=user_id,
                        text_length=len(text),
                        processing_time_ms=processing_time_ms,
                        status="error",
                        error_message=error_msg,
                    ),
                )
                raise HTTPException(status_code=500, detail=f"Ошибка подготовки книги: {error_msg}")

        @self.app.get("/files")
        async def get_files():
            try:
                files = []
                for file_path in self.config.audio_dir.glob("*"):
                    if file_path.suffix.lower() in [".mp3", ".ogg", ".wav"]:
                        stat = file_path.stat()
                        files.append({
                            "name": file_path.name,
                            "size": f"{stat.st_size / 1024 / 1024:.1f} MB",
                            "time": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                        })
                files.sort(key=lambda x: x["time"], reverse=True)
                return files
            except Exception as e:
                logger.error(f"Error getting files: {e}")
                return []

        @self.app.delete("/files/cleanup")
        async def cleanup_files(days: int = Query(7, ge=1, le=365), delete_all: bool = Query(False)):
            try:
                deleted_count = 0
                deleted_size = 0
                now = datetime.now().timestamp()
                for file_path in self.config.audio_dir.glob("*"):
                    if file_path.suffix.lower() in [".mp3", ".ogg", ".wav"]:
                        file_age_days = (now - file_path.stat().st_mtime) / 86400
                        if delete_all or file_age_days > days:
                            file_size = file_path.stat().st_size
                            file_path.unlink()
                            deleted_count += 1
                            deleted_size += file_size
                            logger.info(f"Deleted {file_path.name}")
                return {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "deleted_size_mb": f"{deleted_size / 1024 / 1024:.1f}",
                    "message": f"Удалено {deleted_count} файлов ({deleted_size / 1024 / 1024:.1f} MB)",
                }
            except Exception as e:
                logger.error(f"Error cleaning up files: {e}")
                raise HTTPException(status_code=500, detail=f"Ошибка очистки: {str(e)}")

        @self.app.delete("/files/all")
        async def delete_all_files():
            try:
                deleted_count = 0
                deleted_size = 0
                for file_path in self.config.audio_dir.glob("*"):
                    if file_path.suffix.lower() in [".mp3", ".ogg", ".wav"]:
                        file_size = file_path.stat().st_size
                        file_path.unlink()
                        deleted_count += 1
                        deleted_size += file_size
                        logger.info(f"Deleted {file_path.name}")
                return {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "deleted_size_mb": f"{deleted_size / 1024 / 1024:.1f}",
                    "message": f"Удалено {deleted_count} файлов ({deleted_size / 1024 / 1024:.1f} MB)",
                }
            except Exception as e:
                logger.error(f"Error deleting all files: {e}")
                raise HTTPException(status_code=500, detail=f"Ошибка удаления: {str(e)}")

        @self.app.get("/voices")
        async def get_voices():
            return {
                "status": "success",
                "voices": self.voice_manager.get_voice_definitions(),
                "supported_formats": ["mp3", "oggopus", "lpcm"],
                "sample_rates": [8000, 16000, 48000],
                "features": ["mixed_language", "premium_voices", "batch_processing"],
            }

        @self.app.get("/api/history")
        async def get_history(request: Request):
            session_id = request.cookies.get("session_id")
            if not session_id:
                return {"files": []}
            loop = asyncio.get_running_loop()
            user_id = await loop.run_in_executor(None, lambda: get_or_create_user(session_id))
            files = await loop.run_in_executor(None, lambda: get_user_files(user_id))
            return {"files": files}

        @self.app.get("/api/stats")
        async def get_stats(request: Request):
            session_id = request.cookies.get("session_id")
            if not session_id:
                return {"stats": {}}
            loop = asyncio.get_running_loop()
            user_id = await loop.run_in_executor(None, lambda: get_or_create_user(session_id))
            stats = await loop.run_in_executor(None, lambda: get_user_stats(user_id))
            return {"stats": stats}

    def run(self, host: str = "0.0.0.0", port: int = 8084, reload: bool = False):
        import uvicorn
        uvicorn.run(self.app, host=host, port=port, reload=reload)


service = TTSService()
app = service.app

if __name__ == "__main__":
    service.run(port=8084, reload=True)

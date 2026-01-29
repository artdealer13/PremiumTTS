"""Simplified TTS Service - Main application"""
import asyncio
import logging
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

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
from .language_detector import LanguageDetector
from .voice_manager import VoiceManager
from .yandex_client import YandexClient
from .audio_processor import AudioProcessor
from .text_processor import split_text

logger = logging.getLogger(__name__)

class TTSService:
    """Main TTS service - simplified and refactored"""
    
    def __init__(self):
        self.base_dir = Path(__file__).parent.parent
        self.config = Config(self.base_dir)
        init_database()
        # Initialize components
        self.language_detector = LanguageDetector()
        self.voice_manager = VoiceManager()
        self.yandex_client = YandexClient(self.config.service_account)
        self.audio_processor = AudioProcessor()
        # Setup FastAPI
        self.app = FastAPI(
            title="MAgNOlia TTS",
            version="2.0.0",
            description="Professional multilingual TTS"
        )
        self._setup_app()
    
    def _setup_app(self):
        """Setup FastAPI application"""
        # CORS
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # Static files
        self.app.mount("/static", StaticFiles(directory=str(self.config.static_dir)), name="static")
        self.app.mount("/audio", StaticFiles(directory=str(self.config.audio_dir)), name="audio")
        
        # Routes
        self._setup_routes()
        
        # Shutdown hook to close httpx client
        @self.app.on_event("shutdown")
        async def shutdown():
            await self.yandex_client.close()
    
    def _setup_routes(self):
        """Setup API routes"""
        
        @self.app.get("/", response_class=HTMLResponse)
        async def root():
            """Serve main interface"""
            try:
                with open(self.config.templates_dir / "premium_index.html", 'r', encoding='utf-8') as f:
                    return HTMLResponse(content=f.read())
            except Exception as e:
                logger.error(f"Error loading template: {e}")
                raise HTTPException(status_code=500, detail="Error loading interface")
        
        @self.app.post("/synthesize_premium")
        async def synthesize(
            request: Request,
            text: str = Form(...),
            voice: str = Form("oksana"),  # Default to premium voice
            format: str = Form("mp3"),
            sampleRate: str = Form("48000"),
            fileName: Optional[str] = Form(None),  # Deprecated, auto-generated now
            language: str = Form("ru-RU"),
            primaryLanguage: str = Form("ru-RU"),
            outputType: str = Form("combined"),
            voiceRu: Optional[str] = Form(None),
            voiceEn: Optional[str] = Form(None)
        ):
            """Synthesize text to speech with mixed language support (pro: two voices for native accents)"""
            loop = asyncio.get_running_loop()
            session_id = request.cookies.get("session_id") or str(uuid.uuid4())
            user_id = await loop.run_in_executor(None, lambda: get_or_create_user(session_id))
            start_time = time.time()
            try:
                voice_ru = voiceRu or voice
                # Mixed mode: use two voices (RU + EN) for native accents, or fallback to one
                voice_en = voiceEn if (voiceEn and language == "mixed") else voice_ru
                logger.info(f"Synthesis request: lang={language}, voice={voice}, voice_ru={voice_ru}, voice_en={voice_en}, format={format}")
                
                resp = await self._process_synthesis(
                    text=text,
                    voice=voice,
                    format=format,
                    sample_rate=sampleRate,
                    file_name="",  # Auto-generated, fileName parameter ignored
                    language=language,
                    voice_ru=voice_ru,
                    voice_en=voice_en,
                    output_type=outputType
                )
                processing_time_ms = int((time.time() - start_time) * 1000)
                file_size = Path(resp.path).stat().st_size
                await loop.run_in_executor(
                    None,
                    lambda: save_audio_file(
                        user_id=user_id,
                        filename=resp.filename,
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
                resp.set_cookie("session_id", session_id, max_age=31536000)
                return resp
            except HTTPException:
                # Re-raise HTTP exceptions as-is (validation, API errors — не логируем как синтез)
                raise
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
                
                # Provide user-friendly error messages
                if "timeout" in error_msg.lower():
                    raise HTTPException(
                        status_code=504,
                        detail="Превышено время ожидания ответа от Yandex API. Попробуйте уменьшить размер текста или повторить запрос."
                    )
                elif "IAM token" in error_msg or "authentication" in error_msg.lower():
                    raise HTTPException(
                        status_code=401,
                        detail="Ошибка аутентификации. Проверьте service_account_key.json"
                    )
                elif "TTS API error" in error_msg:
                    raise HTTPException(
                        status_code=502,
                        detail=f"Ошибка Yandex TTS API: {error_msg}"
                    )
                else:
                    raise HTTPException(
                        status_code=500,
                        detail=f"Ошибка синтеза речи: {error_msg}"
                    )
        
        @self.app.get("/files")
        async def get_files():
            """Get list of audio files"""
            try:
                files = []
                for file_path in self.config.audio_dir.glob("*"):
                    if file_path.suffix.lower() in ['.mp3', '.ogg', '.wav']:
                        stat = file_path.stat()
                        files.append({
                            'name': file_path.name,
                            'size': f"{stat.st_size / 1024 / 1024:.1f} MB",
                            'time': datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                        })
                files.sort(key=lambda x: x['time'], reverse=True)
                return files
            except Exception as e:
                logger.error(f"Error getting files: {e}")
                return []
        
        @self.app.delete("/files/cleanup")
        async def cleanup_files(days: int = Query(7, ge=1, le=365), delete_all: bool = Query(False)):
            """Clean up old audio files"""
            try:
                deleted_count = 0
                deleted_size = 0
                now = datetime.now().timestamp()
                
                for file_path in self.config.audio_dir.glob("*"):
                    if file_path.suffix.lower() in ['.mp3', '.ogg', '.wav']:
                        file_age_days = (now - file_path.stat().st_mtime) / 86400
                        
                        if delete_all or file_age_days > days:
                            file_size = file_path.stat().st_size
                            file_path.unlink()
                            deleted_count += 1
                            deleted_size += file_size
                            logger.info(f"Deleted old file: {file_path.name}")
                
                return {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "deleted_size_mb": f"{deleted_size / 1024 / 1024:.1f}",
                    "message": f"Удалено {deleted_count} файлов ({deleted_size / 1024 / 1024:.1f} MB)"
                }
            except Exception as e:
                logger.error(f"Error cleaning up files: {e}")
                raise HTTPException(status_code=500, detail=f"Ошибка очистки: {str(e)}")
        
        @self.app.delete("/files/all")
        async def delete_all_files():
            """Delete all audio files (use with caution)"""
            try:
                deleted_count = 0
                deleted_size = 0
                
                for file_path in self.config.audio_dir.glob("*"):
                    if file_path.suffix.lower() in ['.mp3', '.ogg', '.wav']:
                        file_size = file_path.stat().st_size
                        file_path.unlink()
                        deleted_count += 1
                        deleted_size += file_size
                        logger.info(f"Deleted file: {file_path.name}")
                
                return {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "deleted_size_mb": f"{deleted_size / 1024 / 1024:.1f}",
                    "message": f"Удалено {deleted_count} файлов ({deleted_size / 1024 / 1024:.1f} MB)"
                }
            except Exception as e:
                logger.error(f"Error deleting all files: {e}")
                raise HTTPException(status_code=500, detail=f"Ошибка удаления: {str(e)}")
        
        @self.app.get("/voices")
        async def get_voices():
            """Get voice definitions"""
            return {
                "status": "success",
                "voices": self.voice_manager.get_voice_definitions(),
                "supported_formats": ["mp3", "oggopus", "lpcm"],
                "sample_rates": [8000, 16000, 48000],
                "features": ["mixed_language", "premium_voices", "batch_processing"]
            }

        @self.app.get("/api/history")
        async def get_history(request: Request):
            """Получить историю файлов пользователя (по session_id в cookie). БД в executor — не блокирует event loop."""
            session_id = request.cookies.get("session_id")
            if not session_id:
                return {"files": []}
            loop = asyncio.get_running_loop()
            user_id = await loop.run_in_executor(None, lambda: get_or_create_user(session_id))
            files = await loop.run_in_executor(None, lambda: get_user_files(user_id))
            return {"files": files}

        @self.app.get("/api/stats")
        async def get_stats(request: Request):
            """Получить статистику пользователя (по session_id в cookie). БД в executor — не блокирует event loop."""
            session_id = request.cookies.get("session_id")
            if not session_id:
                return {"stats": {}}
            loop = asyncio.get_running_loop()
            user_id = await loop.run_in_executor(None, lambda: get_or_create_user(session_id))
            stats = await loop.run_in_executor(None, lambda: get_user_stats(user_id))
            return {"stats": stats}
    
    async def _process_synthesis(
        self,
        text: str,
        voice: str,
        format: str,
        sample_rate: str,
        file_name: str,  # Ignored - auto-generated
        language: str,
        voice_ru: str,
        voice_en: str,
        output_type: str
    ) -> FileResponse:
        """Process text synthesis"""
        # Validate text length (max 50,000 characters)
        if len(text) > 50000:
            raise HTTPException(status_code=400, detail="Text too long. Maximum 50,000 characters.")
        
        if not text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty.")
        
        # Validate voice
        if language == "mixed":
            if not voice_ru:
                raise HTTPException(status_code=400, detail="Голос для русского обязателен в режиме микс.")
            if not voice_en:
                voice_en = voice_ru
        else:
            if not voice:
                raise HTTPException(status_code=400, detail="Voice is required")
        
        # Validate format
        valid_formats = ['mp3', 'oggopus', 'lpcm']
        if format not in valid_formats:
            raise HTTPException(status_code=400, detail=f"Invalid format. Must be one of: {', '.join(valid_formats)}")
        
        # Validate sample rate
        valid_rates = ['48000', '16000', '8000']
        if sample_rate not in valid_rates:
            raise HTTPException(status_code=400, detail=f"Invalid sample rate. Must be one of: {', '.join(valid_rates)}")
        
        # Mixed mode: restrict to safe voices (RU from map, EN only john/lea)
        if language == "mixed":
            voice_ru = self.voice_manager.get_voice_for_language(voice_ru, "ru-RU")
            voice_en = self.voice_manager.get_voice_for_language(voice_en, "en-US")
        
        iam_token = await self.yandex_client.get_iam_token()
        folder_id = self.config.service_account.get("folder_id", "")
        
        # Detect language segments
        if language == "mixed":
            segments = self.language_detector.detect_segments(text)
            if len(segments) > 100:
                raise HTTPException(
                    status_code=400,
                    detail="Слишком много переключений языков (лимит 100 сегментов). Упростите текст или сократите микс."
                )
            ru_count = sum(1 for s in segments if s['language'] == 'ru-RU')
            en_count = sum(1 for s in segments if s['language'] == 'en-US')
            logger.info(f"Detected {len(segments)} segments: {ru_count} RU, {en_count} EN")
        else:
            text_chunks = split_text(text)
            segments = [{'text': chunk, 'language': language} for chunk in text_chunks]
        
        # Synthesize segments
        audio_chunks, errors = await self._synthesize_segments(
            segments, voice, voice_ru, voice_en, format, sample_rate, 
            language, iam_token, folder_id
        )
        
        # Validate that we got at least some audio
        if not audio_chunks:
            first = (errors[0] if errors else "").lower()
            if "401" in first or "unauthorized" in first or "permissiondenied" in first:
                raise HTTPException(
                    status_code=401,
                    detail="Yandex вернул 401/PermissionDenied. Проверьте folder_id и роли сервисного аккаунта (SpeechKit TTS) в этом folder. Подробно: YANDEX_SETUP.md",
                )
            if "tts api error" in first:
                raise HTTPException(status_code=502, detail=f"Ошибка Yandex TTS: {errors[0]}")
            raise HTTPException(
                status_code=500,
                detail="Synthesis failed - no audio chunks generated. Проверьте ключ/права Yandex и выбранные голоса.",
            )
        
        if len(audio_chunks) != len(segments):
            logger.warning(f"Only {len(audio_chunks)}/{len(segments)} segments synthesized successfully")
        
        # Combine audio
        if len(audio_chunks) == 1:
            final_audio = audio_chunks[0]
        else:
            try:
                final_audio = await self.audio_processor.combine_chunks(
                    audio_chunks, format, len(segments)
                )
            except Exception as e:
                logger.error(f"Audio combination failed: {e}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to combine audio chunks: {str(e)}"
                )
        
        # Generate automatic filename
        file_extension = {'mp3': 'mp3', 'oggopus': 'ogg', 'lpcm': 'wav'}.get(format, 'mp3')
        lang_prefix = "MIXED" if language == "mixed" else ("RU" if language == "ru-RU" else "EN")
        
        # Auto-generate filename with timestamp and voice
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_filename = f"{lang_prefix}_{voice}_{timestamp}"
        output_filename = f"{base_filename}.{file_extension}"
        
        # Check for duplicates and add suffix if needed
        output_path = self.config.audio_dir / output_filename
        counter = 1
        while output_path.exists():
            output_filename = f"{base_filename}_{counter}.{file_extension}"
            output_path = self.config.audio_dir / output_filename
            counter += 1
            if counter > 1000:  # Safety limit
                raise Exception("Too many duplicate files")
        
        output_path.write_bytes(final_audio)
        logger.info(f"Saved audio file: {output_filename} ({len(final_audio) / 1024 / 1024:.1f} MB)")
        
        media_type = "audio/mpeg" if format == "mp3" else ("audio/wav" if format == "lpcm" else "audio/ogg")
        return FileResponse(
            path=str(output_path),
            filename=output_filename,
            media_type=media_type
        )
    
    async def _synthesize_segments(
        self,
        segments: List[Dict[str, Any]],
        voice: str,
        voice_ru: str,
        voice_en: str,
        format: str,
        sample_rate: str,
        language: str,
        iam_token: str,
        folder_id: str
    ) -> tuple[List[bytes], List[str]]:
        """Synthesize all segments in parallel.

        Returns (audio_chunks, errors) where errors are stringified exceptions.
        """
        batch_size = 5 if len(segments) > 10 else len(segments)
        audio_chunks = []
        errors: List[str] = []
        
        for batch_start in range(0, len(segments), batch_size):
            batch_end = min(batch_start + batch_size, len(segments))
            batch_segments = segments[batch_start:batch_end]
            
            tasks = []
            for seg in batch_segments:
                if language == "mixed":
                    # Pro: use RU voice for ru-RU segments, EN voice for en-US — native accents
                    seg_voice = voice_ru if seg["language"] == "ru-RU" else voice_en
                else:
                    seg_voice = voice
                actual_voice = seg_voice
                
                # Synthesize - FULLY ASYNC (no executor needed!)
                task = self.yandex_client.synthesize(
                    seg['text'],
                    actual_voice,
                    seg['language'],
                    format if format != 'oggopus' else 'oggopus',
                    sample_rate,
                    folder_id,
                    iam_token
                )
                tasks.append(task)
            
            # Wait for batch
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for i, result in enumerate(batch_results):
                if isinstance(result, Exception):
                    seg = batch_segments[i]
                    error_msg = str(result)
                    logger.error(f"Synthesis failed for segment '{seg['text'][:50]}...': {error_msg}")
                    errors.append(error_msg)
                    # Don't fail completely - log and continue
                    # But if all segments fail, we'll catch it later
                else:
                    if result and len(result) > 0:
                        audio_chunks.append(result)
                    else:
                        logger.warning(f"Empty audio chunk received for segment {i}")
        
        return audio_chunks, errors
    
    def run(self, host: str = "0.0.0.0", port: int = 8084, reload: bool = False):
        """Run the service"""
        import uvicorn
        uvicorn.run(self.app, host=host, port=port, reload=reload)

# Create service instance
service = TTSService()
app = service.app

if __name__ == "__main__":
    service.run(port=8084, reload=True)

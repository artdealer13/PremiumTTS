from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse
from loguru import logger

from .database import async_get_or_create_user, async_get_user_files, async_get_user_stats
from .http_presenters import build_cleanup_response


def register_static_routes(app, service: Any) -> None:
    @app.get("/", response_class=HTMLResponse)
    async def root():
        try:
            with open(service.config.templates_dir / "premium_index.html", "r", encoding="utf-8") as f:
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

    @app.get("/manifest.webmanifest")
    async def manifest():
        manifest_path = service.config.static_dir / "manifest.webmanifest"
        if not manifest_path.exists():
            raise HTTPException(status_code=404, detail="Manifest not found")
        return FileResponse(
            path=str(manifest_path),
            media_type="application/manifest+json",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/sw.js")
    async def service_worker():
        sw_path = service.config.static_dir / "sw.js"
        if not sw_path.exists():
            raise HTTPException(status_code=404, detail="Service worker not found")
        return FileResponse(
            path=str(sw_path),
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/offline.html", response_class=HTMLResponse)
    async def offline_page():
        offline_template = service.config.templates_dir / "offline.html"
        try:
            with open(offline_template, "r", encoding="utf-8") as f:
                return HTMLResponse(content=f.read())
        except (FileNotFoundError, OSError):
            return HTMLResponse(
                content="<h1>Offline</h1><p>Сервис временно недоступен.</p>",
                status_code=200,
            )

    @app.get("/demo/highlight", response_class=HTMLResponse)
    async def highlight_demo():
        """Demo page for highlight player (killer feature)"""
        try:
            with open(service.config.templates_dir / "highlight_demo.html", "r", encoding="utf-8") as f:
                return HTMLResponse(content=f.read())
        except (FileNotFoundError, OSError) as e:
            logger.error(f"Error loading highlight demo template: {e}")
            raise HTTPException(status_code=500, detail="Error loading demo")

    @app.get("/files")
    async def get_files():
        try:
            files = []
            for file_path in service._iter_safe_audio_files():
                stat = file_path.stat()
                files.append(
                    {
                        "name": file_path.name,
                        "size": f"{stat.st_size / 1024 / 1024:.1f} MB",
                        "time": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
            files.sort(key=lambda x: x["time"], reverse=True)
            return files
        except OSError as e:
            logger.error(f"Error getting files: {e}")
            return []

    @app.delete("/files/cleanup")
    async def cleanup_files(days: int = Query(7, ge=1, le=365), delete_all: bool = Query(False)):
        try:
            now = datetime.now().timestamp()

            def _is_expired(file_path: Path) -> bool:
                if delete_all:
                    return True
                file_age_days = (now - file_path.stat().st_mtime) / 86400
                return file_age_days > days

            audio_candidates = [p for p in service._iter_safe_audio_files() if _is_expired(p)]
            temp_candidates = [p for p in service._iter_safe_temp_audio_files() if _is_expired(p)]

            deleted_audio_count, deleted_audio_size = service._delete_file_batch(audio_candidates)
            deleted_temp_count, deleted_temp_size = service._delete_file_batch(temp_candidates)
            return build_cleanup_response(
                deleted_audio_count=deleted_audio_count,
                deleted_temp_count=deleted_temp_count,
                deleted_audio_size=deleted_audio_size,
                deleted_temp_size=deleted_temp_size,
            )
        except OSError as e:
            logger.error(f"Error cleaning up files: {e}")
            raise HTTPException(status_code=500, detail=f"Ошибка очистки: {str(e)}")

    @app.delete("/files/all")
    async def delete_all_files():
        try:
            audio_candidates = list(service._iter_safe_audio_files())
            temp_candidates = list(service._iter_safe_temp_audio_files())

            deleted_audio_count, deleted_audio_size = service._delete_file_batch(audio_candidates)
            deleted_temp_count, deleted_temp_size = service._delete_file_batch(temp_candidates)
            return build_cleanup_response(
                deleted_audio_count=deleted_audio_count,
                deleted_temp_count=deleted_temp_count,
                deleted_audio_size=deleted_audio_size,
                deleted_temp_size=deleted_temp_size,
            )
        except OSError as e:
            logger.error(f"Error deleting all files: {e}")
            raise HTTPException(status_code=500, detail=f"Ошибка удаления: {str(e)}")

    @app.get("/voices")
    async def get_voices():
        return {
            "status": "success",
            "voices": service.voice_manager.get_voice_definitions(),
            "supported_formats": ["mp3", "oggopus", "lpcm"],
            "sample_rates": [8000, 16000, 48000],
            "features": ["mixed_language", "tts_voices", "batch_processing"],
        }

    @app.get("/api/history")
    async def get_history(request: Request):
        session_id = request.cookies.get("session_id")
        if not session_id:
            return {"files": []}
        user_id = await async_get_or_create_user(session_id)
        files = await async_get_user_files(user_id)
        return {"files": files}

    @app.get("/api/stats")
    async def get_stats(request: Request):
        session_id = request.cookies.get("session_id")
        if not session_id:
            return {"stats": {}}
        user_id = await async_get_or_create_user(session_id)
        stats = await async_get_user_stats(user_id)
        return {"stats": stats}

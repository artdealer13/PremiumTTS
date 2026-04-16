import hashlib
import html
import json
import logging
import re
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from fastapi import Body, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse
from loguru import logger

from .database import (
    async_count_audio_files,
    async_get_audio_file_by_filename,
    async_get_or_create_user,
    async_get_recent_audio_files,
    async_get_user_files,
    async_get_user_stats,
    async_save_audio_file,
    async_update_audio_file_state,
)
from .http_presenters import build_cleanup_response


frontend_logger = logging.getLogger("frontend_events")


def css_version(path: str) -> str:
    """Return first 8 chars of file md5 hash, or 'dev' on error."""
    try:
        data = Path(path).read_bytes()
        return hashlib.md5(data).hexdigest()[:8]
    except OSError:
        return "dev"


def register_static_routes(app, service: Any) -> None:
    def _slug(value: str, fallback: str = "tts", max_len: int = 28) -> str:
        raw = re.sub(r"[^0-9a-zA-Zа-яА-Я]+", "_", (value or "").strip())
        raw = raw.strip("_").lower()
        if not raw:
            return fallback
        return raw[:max_len]

    def _display_name_from_meta(
        *,
        created_at: Optional[datetime],
        filename: str,
        text_preview: str = "",
        voice: str = "",
        language: str = "",
    ) -> str:
        safe_name = filename or "audio.mp3"
        ext = Path(safe_name).suffix.lstrip(".") or "mp3"

        is_cache = safe_name.upper().startswith("CACHE_")
        if not is_cache:
            return safe_name

        ts = (created_at or datetime.now()).strftime("%Y-%m-%d_%H%M")
        lang_tag = _slug((language or "ru-RU").replace("-", "_"), fallback="ru")
        voice_tag = _slug(voice, fallback="voice")
        snippet = _slug((text_preview or "")[:70], fallback="text", max_len=36)
        return f"synthesis_{ts}_{voice_tag}_{lang_tag}_{snippet}.{ext}"

    def _history_status_from_file(file_path: Path) -> tuple[str, int]:
        """Classify file state for history rendering and repair workflow."""
        try:
            if not file_path.is_file():
                return "missing", 0
            stat = file_path.stat()
            if stat.st_size <= 0:
                return "corrupt", 0
            return "ready", int(stat.st_size)
        except OSError:
            return "corrupt", 0

    async def _repair_history_index(limit: int = 2000) -> dict[str, int]:
        audio_dir = service.config.audio_dir.resolve()
        indexed_rows = await async_get_recent_audio_files(limit=limit)

        checked = 0
        updated = 0
        indexed_new = 0

        for row in indexed_rows:
            filename = str((row or {}).get("filename") or "").strip()
            row_id = row.get("id")
            if not filename or not isinstance(row_id, int):
                continue
            safe_path = (audio_dir / filename).resolve()
            if safe_path.parent != audio_dir:
                continue
            status, size = _history_status_from_file(safe_path)
            checked += 1
            if str(row.get("status") or "ready") != status:
                await async_update_audio_file_state(row_id, status=status, file_size=size or None)
                updated += 1

        for file_path in service._iter_safe_audio_files():
            existing = await async_get_audio_file_by_filename(file_path.name)
            if existing:
                continue
            status, size = _history_status_from_file(file_path)
            await async_save_audio_file(
                user_id=None,
                filename=file_path.name,
                text_preview="",
                voice="unknown",
                language="unknown",
                format=file_path.suffix.lstrip(".") or "mp3",
                file_size=size,
                output_type="combined",
                duration_ms=None,
                request_id=None,
                status=status,
            )
            indexed_new += 1

        return {"checked": checked, "updated": updated, "indexed_new": indexed_new}

    async def _collect_history_payload(request: Request) -> tuple[list[dict[str, Any]], str]:
        session_id = request.cookies.get("session_id")
        source = "global_fallback"
        files = []

        if session_id:
            user_id = await async_get_or_create_user(session_id)
            files = await async_get_user_files(user_id)
            source = "session"

        if not files:
            files = await async_get_recent_audio_files(limit=300)
            source = "global_fallback"

        audio_dir = service.config.audio_dir.resolve()
        visible_files = []

        for row in files:
            filename = (row or {}).get("filename")
            if not filename:
                continue

            file_path = (audio_dir / filename).resolve()
            if file_path.parent != audio_dir:
                continue
            status, size = _history_status_from_file(file_path)

            item = dict(row)
            created = row.get("created_at")
            created_dt = None
            if isinstance(created, str):
                try:
                    created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                except ValueError:
                    created_dt = None
            item["display_name"] = _display_name_from_meta(
                created_at=created_dt,
                filename=filename,
                text_preview=str(row.get("text_preview") or ""),
                voice=str(row.get("voice") or ""),
                language=str(row.get("language") or ""),
            )
            item["status"] = status
            item["file_size"] = int(size or row.get("file_size") or 0)
            item["can_retry"] = status in {"missing", "corrupt"}
            item["file_url"] = f"/audio/{quote(filename)}" if status == "ready" else None
            visible_files.append(item)

        return visible_files, source

    def _render_history_cards_html(items: list[dict[str, Any]]) -> str:
        if not items:
            return (
                '<article class="history-synth-card history-synth-card--empty rounded-2xl border border-dashed border-white/15 bg-slate-900/60 p-4 text-sm text-slate-400" data-history-card>'
                "<p>История пока пуста. Первый синтез появится здесь.</p>"
                "</article>"
            )

        status_labels = {
            "ready": "Готов",
            "missing": "Нет файла",
            "corrupt": "Поврежден",
        }

        cards: list[str] = []
        for item in items:
            filename = str(item.get("filename") or "")
            key = html.escape(filename, quote=True)
            preview = html.escape(str(item.get("text_preview") or "").strip() or "Без превью")
            created_raw = str(item.get("created_at") or "")
            created = html.escape(created_raw.replace("T", " ").replace("Z", "")[:19] or "-")
            voice = html.escape(str(item.get("voice") or "-").strip() or "-")
            size_bytes = int(item.get("file_size") or 0)
            size = f"{size_bytes / 1024 / 1024:.1f} MB" if size_bytes > 0 else "-"
            status = str(item.get("status") or "ready")
            status_label = html.escape(status_labels.get(status, status))
            file_url = str(item.get("file_url") or "")
            safe_url = html.escape(file_url, quote=True)
            can_retry = bool(item.get("can_retry"))
            retry_hidden = "" if can_retry else " hidden"
            retry_aria = "Повторить синтез"

            cards.append(
                (
                    '<article class="history-synth-card group relative overflow-hidden rounded-2xl border border-white/10 bg-slate-900/75 p-4 shadow-[0_12px_35px_rgba(2,6,23,0.36)] transition-all duration-300 hover:-translate-y-0.5 hover:border-brand-500/35 hover:shadow-[0_18px_42px_rgba(23,70,162,0.28)]" data-history-card data-history-card-id="{key}">'
                    '<div class="history-synth-card__player mb-3 rounded-xl border border-white/10 bg-slate-950/70 p-2" data-card-player></div>'
                    '<div class="history-synth-card__content min-w-0">'
                    '<p class="history-synth-card__preview truncate text-sm font-medium text-slate-100" data-card-preview>{preview}</p>'
                    '<div class="history-synth-card__meta mt-2 flex flex-wrap gap-2 text-xs text-slate-400">'
                    '<span class="rounded-md bg-white/5 px-2 py-1" data-card-date>{created}</span>'
                    '<span class="rounded-md bg-white/5 px-2 py-1" data-card-voice>{voice}</span>'
                    '<span class="rounded-md bg-white/5 px-2 py-1" data-card-size>{size}</span>'
                    '<span data-card-status class="history-status-pill inline-flex items-center rounded-full border border-brand-500/30 bg-brand-500/15 px-2 py-1 text-[11px] font-semibold text-brand-50">{status_label}</span>'
                    "</div>"
                    "</div>"
                    '<div class="history-synth-card__actions mt-3 flex flex-wrap gap-2">'
                    '<a class="history-card-btn inline-flex items-center rounded-lg border border-white/15 bg-white/5 px-2.5 py-1.5 text-xs font-medium text-slate-200 transition-colors duration-200 hover:bg-white/10" data-card-download href="{safe_url}" download>Скачать</a>'
                    '<button type="button" class="history-card-btn history-card-btn--retry inline-flex items-center rounded-lg border border-emerald-400/35 bg-emerald-500/15 px-2.5 py-1.5 text-xs font-medium text-emerald-100 transition-colors duration-200 hover:bg-emerald-500/25" data-retry-key="{key}" aria-label="{retry_aria}"{retry_hidden}>Повторить</button>'
                    '<button type="button" class="history-card-btn history-card-btn--delete inline-flex items-center rounded-lg border border-rose-400/35 bg-rose-500/15 px-2.5 py-1.5 text-xs font-medium text-rose-100 transition-colors duration-200 hover:bg-rose-500/25" data-remove-key="{key}" aria-label="Удалить">Удалить</button>'
                    "</div>"
                    "</article>"
                ).format(
                    key=key,
                    preview=preview,
                    created=created,
                    voice=voice,
                    size=size,
                    status_label=status_label,
                    safe_url=safe_url,
                    retry_aria=retry_aria,
                    retry_hidden=retry_hidden,
                )
            )

        return "".join(cards)

    frontend_diag = {
        "error_count": 0,
        "fatal_count": 0,
        "broken": False,
        "last_error": None,
        "last_source": None,
        "last_boot_ok": None,
        "updated_at": None,
    }

    @app.get("/", response_class=HTMLResponse)
    async def root():
        try:
            css_v = css_version(str(service.config.base_dir / "static/css/premium-main.css"))
            css_v2 = css_version(str(service.config.base_dir / "static/css/highlight-player.css"))
            css_tw = css_version(str(service.config.base_dir / "static/css/tailwind.min.css"))
            css_tw_generated = css_version(
                str(service.config.base_dir / "static/css/tailwind.generated.css")
            )
            js_app_v = css_version(str(service.config.base_dir / "static/js/app.js"))
            js_highlight_v = css_version(
                str(service.config.base_dir / "static/js/highlight-player.js")
            )
            with open(
                service.config.templates_dir / "premium_index.html", "r", encoding="utf-8"
            ) as f:
                rendered = (
                    f.read()
                    .replace("{{ css_v }}", css_v)
                    .replace("{{ css_v2 }}", css_v2)
                    .replace("{{ css_tw }}", css_tw)
                    .replace("{{ css_tw_generated }}", css_tw_generated)
                    .replace("{{ js_app_v }}", js_app_v)
                    .replace("{{ js_highlight_v }}", js_highlight_v)
                )
                return HTMLResponse(
                    content=rendered,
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

    @app.get("/favicon.ico")
    async def favicon():
        favicon_path = service.config.static_dir / "icons/icon-192.svg"
        if not favicon_path.exists():
            raise HTTPException(status_code=404, detail="Favicon not found")
        return FileResponse(
            path=str(favicon_path),
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=3600"},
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
            with open(
                service.config.templates_dir / "highlight_demo.html", "r", encoding="utf-8"
            ) as f:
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
                if stat.st_size <= 0:
                    continue
                created_dt = datetime.fromtimestamp(stat.st_mtime)
                files.append(
                    {
                        "name": file_path.name,
                        "display_name": _display_name_from_meta(
                            created_at=created_dt,
                            filename=file_path.name,
                        ),
                        "size": f"{stat.st_size / 1024 / 1024:.1f} MB",
                        "time": created_dt.strftime("%Y-%m-%d %H:%M:%S"),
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
            "features": ["mixed_language", "tts_voices"],
        }

    @app.get("/api/history")
    async def get_history(request: Request):
        visible_files, source = await _collect_history_payload(request)

        return {"files": visible_files, "source": source}

    @app.get("/partials/history", response_class=HTMLResponse)
    async def partial_history(request: Request):
        visible_files, _ = await _collect_history_payload(request)
        items_html = _render_history_cards_html(visible_files)
        fragment_template = service.config.templates_dir / "history_fragment.html"

        try:
            with open(fragment_template, "r", encoding="utf-8") as f:
                rendered = (
                    f.read()
                    .replace("{{ history_count }}", str(len(visible_files)))
                    .replace("{{ history_items }}", items_html)
                )
        except (FileNotFoundError, OSError):
            rendered = (
                '<div id="history-list-container">'
                '<div id="unifiedHistoryList" class="history-cards-grid grid gap-3 sm:grid-cols-2" aria-live="polite" data-history-count="{count}">{items}</div>'
                "</div>"
            ).format(count=len(visible_files), items=items_html)

        return HTMLResponse(content=rendered)

    @app.post("/history/repair")
    async def repair_history_index():
        stats = await _repair_history_index(limit=5000)
        return {"ok": True, "stats": stats}

    async def bootstrap_history_index():
        try:
            total = await async_count_audio_files()
            if total == 0:
                stats = await _repair_history_index(limit=5000)
                logger.info(f"History index auto-repair completed: {stats}")
        except Exception as e:
            logger.warning(f"History index auto-repair skipped: {e}")

    app.state.bootstrap_history_index = bootstrap_history_index

    @app.get("/api/stats")
    async def get_stats(request: Request):
        session_id = request.cookies.get("session_id")
        if not session_id:
            return {"stats": {}}
        user_id = await async_get_or_create_user(session_id)
        stats = await async_get_user_stats(user_id)
        return {"stats": stats}

    @app.post("/api/frontend/log")
    async def frontend_log(request: Request, payload: dict[str, Any] = Body(default_factory=dict)):
        body = dict(payload)
        if "severity" not in body and "level" in body:
            body["severity"] = body.get("level")

        severity = str(body.get("severity", "info")).lower()
        if severity == "warn":
            severity = "warning"
        source = str(body.get("source", "browser")).strip().lower() or "browser"
        if "source" not in body:
            user_agent = request.headers.get("user-agent", "").lower()
            if "curl/" in user_agent:
                source = "manual"
        event = str(body.get("event", "event")).strip() or "event"
        message = str(body.get("message", "")).strip()
        source_url = str(body.get("url", "")).strip()

        event_payload = {
            "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "service": "frontend",
            "event": body.get("event"),
            "severity": body.get("severity", "info"),
            "route": body.get("route"),
            "session_id": body.get("session_id"),
            "request_id": body.get("request_id"),
            "source": body.get("source", "browser"),
            "data": body.get("data") or body,
        }
        frontend_logger.info(json.dumps(event_payload, ensure_ascii=False))

        frontend_diag["last_source"] = source

        if event == "app_boot_ok" and source == "browser":
            logger.info("frontend boot ok")
            frontend_diag["last_boot_ok"] = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )
            frontend_diag["updated_at"] = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )
            return {"status": "ok"}

        if severity in {"error", "fatal"}:
            frontend_diag["error_count"] += 1
            frontend_diag["last_error"] = {
                "event": event,
                "message": message,
                "url": source_url,
                "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }
            frontend_diag["updated_at"] = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )
        if severity == "fatal":
            frontend_diag["fatal_count"] += 1
            if source == "browser":
                frontend_diag["broken"] = True

        client_ip = request.client.host if request.client else "unknown"
        log_line = f"[FRONTEND/{severity.upper()}] event={event} ip={client_ip}"

        if severity in {"error", "fatal"}:
            logger.error(log_line)
        elif severity == "warning":
            logger.warning(log_line)
        else:
            logger.info(log_line)

        return {"status": "ok"}

    @app.post("/api/frontend/reset")
    async def frontend_reset():
        frontend_diag["error_count"] = 0
        frontend_diag["fatal_count"] = 0
        frontend_diag["broken"] = False
        frontend_diag["last_error"] = None
        frontend_diag["last_source"] = None
        frontend_diag["last_boot_ok"] = None
        frontend_diag["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        return {
            "ok": True,
            "status": frontend_diag,
        }

    @app.get("/api/frontend/status")
    async def frontend_status():
        return {
            "status": "ok",
            "frontend": frontend_diag,
        }

    @app.get("/api/frontend/events_debug")
    async def frontend_events_debug(
        hours: int = Query(default=24, ge=1, le=168),
        severity: Optional[str] = Query(default=None),
    ):
        severity_rank = {
            "info": 0,
            "warn": 1,
            "warning": 1,
            "error": 2,
            "fatal": 3,
        }

        min_rank = None
        if severity is not None:
            normalized = severity.strip().lower()
            if normalized not in severity_rank:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid severity. Allowed: info, warn, error, fatal",
                )
            min_rank = severity_rank[normalized]

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        log_path = service.config.logs_dir / "frontend_events.log"
        if not log_path.exists():
            return {"events": []}

        try:
            recent_lines: deque[str] = deque(maxlen=5000)
            with open(log_path, "r", encoding="utf-8") as log_file:
                for line in log_file:
                    if line.strip():
                        recent_lines.append(line)
        except OSError as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to read frontend events log: {exc}",
            ) from exc

        events: list[dict[str, Any]] = []

        for line in recent_lines:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue

            ts_raw = event.get("ts")
            event_ts = None
            if isinstance(ts_raw, str) and ts_raw.strip():
                ts_value = ts_raw.strip()
                if ts_value.endswith("Z"):
                    ts_value = ts_value[:-1] + "+00:00"
                try:
                    parsed = datetime.fromisoformat(ts_value)
                    if parsed.tzinfo is not None:
                        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
                    event_ts = parsed
                except ValueError:
                    event_ts = None

            if event_ts is not None and event_ts < cutoff:
                continue

            if min_rank is not None:
                event_severity = str(event.get("severity", "info")).strip().lower()
                if severity_rank.get(event_severity, 0) < min_rank:
                    continue

            events.append(event)

        return {
            "events": events,
        }

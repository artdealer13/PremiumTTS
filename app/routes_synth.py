import asyncio
import html as html_lib
import json
import re
import time
import uuid
from typing import Any, Optional, Tuple
from collections import deque
from urllib.parse import quote
from datetime import datetime

import httpx
from fastapi import BackgroundTasks, Form, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from loguru import logger

from .database import async_log_synthesis, async_save_audio_file
from .exceptions import TTSAppError, ValidationError
from .http_presenters import build_error_detail, build_synthesize_v2_response
from .http_models import SynthesizeV2Response
from .http_session import prepare_synthesis_request_context, set_session_cookie
from .http_validation import ensure_preview_language
from .constants import serialize_tts_reason_codes
from .settings import settings
from .voice_roles import get_supported_roles
from .tts_providers import TTSProvider
from .middleware.rate_limit import limiter
from .services.synthesis_engine import build_partial_synthesis_status


def register_synth_routes(app, service: Any) -> None:
    progress_states: dict[str, dict[str, Any]] = {}
    known_request_ids: set[str] = set()
    progress_ready_events: dict[str, asyncio.Event] = {}

    def _mark_request_known(request_id: str) -> None:
        if not request_id:
            return
        known_request_ids.add(request_id)
        progress_ready_events.setdefault(request_id, asyncio.Event())

    def _upsert_progress_state(request_id: str, event: dict[str, Any]) -> None:
        if not request_id:
            return
        _mark_request_known(request_id)
        existing = progress_states.get(request_id)
        payload = {
            **(existing or {}),
            **event,
            "request_id": request_id,
            "updated_at": time.monotonic(),
        }
        history = deque(payload.get("history", []), maxlen=20)
        history.append({k: v for k, v in event.items() if k != "history"})
        payload["history"] = list(history)
        progress_states[request_id] = payload
        progress_ready_events[request_id].set()

    @app.get("/synthesize_progress/{request_id}")
    async def synthesize_progress_stream(request_id: str):
        if request_id not in known_request_ids:
            raise HTTPException(status_code=404, detail="Unknown request_id")

        ready_event = progress_ready_events.setdefault(request_id, asyncio.Event())
        if request_id not in progress_states:
            try:
                await asyncio.wait_for(ready_event.wait(), timeout=0.3)
            except asyncio.TimeoutError:
                pass

        async def event_stream():
            last_updated = None
            idle_ticks = 0
            while True:
                state = progress_states.get(request_id)
                if state is None:
                    idle_ticks += 1
                    if idle_ticks % 20 == 0:
                        yield ": keepalive\n\n"
                    await asyncio.sleep(0.25)
                    continue

                updated_at = state.get("updated_at")
                if updated_at != last_updated:
                    event_name = state.get("event", "progress")
                    payload = {
                        "request_id": request_id,
                        "progress": state.get("progress", 0),
                        "seconds_elapsed": state.get("seconds_elapsed", 0),
                        "estimated_remaining": state.get("estimated_remaining", 0),
                        "chunk_done": state.get("chunk_done", 0),
                        "total_chunks": state.get("total_chunks", 0),
                        "success": state.get("success", True),
                        "error": state.get("error", ""),
                    }
                    yield f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                    last_updated = updated_at
                    idle_ticks = 0

                    if event_name in {"finished", "failed"}:
                        break
                else:
                    idle_ticks += 1
                    if idle_ticks % 20 == 0:
                        yield ": keepalive\n\n"

                await asyncio.sleep(0.25)

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    def _slug(value: str, fallback: str = "tts", max_len: int = 24) -> str:
        raw = re.sub(r"[^0-9a-zA-Zа-яА-Я]+", "_", (value or "").strip())
        raw = raw.strip("_").lower()
        if not raw:
            return fallback
        return raw[:max_len]

    def _ext_from_format(fmt: str) -> str:
        return {"mp3": "mp3", "oggopus": "ogg", "lpcm": "wav"}.get(fmt, "mp3")

    def _display_filename(text: str, voice: str, language: str, fmt: str) -> str:
        ts = datetime.now().strftime("%Y-%m-%d_%H%M")
        lang_tag = _slug((language or "ru-RU").replace("-", "_"), fallback="ru")
        voice_tag = _slug(voice, fallback="voice")
        text_snippet = _slug(text[:70], fallback="text", max_len=40)
        return f"synthesis_{ts}_{voice_tag}_{lang_tag}_{text_snippet}.{_ext_from_format(fmt)}"

    def _resolve_effective_ssml(text: str, use_ssml: bool) -> Tuple[bool, bool]:
        text_len = len((text or "").strip())
        auto_enabled = (not use_ssml) and text_len > settings.YANDEX_UNIFIED_SSML_THRESHOLD
        return use_ssml or auto_enabled, auto_enabled

    def _augment_tts_user_message(message: str, voice: str, style: str) -> str:
        if not message:
            return message

        message_lower = message.lower()

        # Rate limit error
        if (
            "429" in message_lower
            or "too many requests" in message_lower
            or "rate limit" in message_lower
        ):
            return (
                "Слишком много запросов к Yandex API. Подождите 30-60 секунд и повторите запрос. "
                "Если проблема повторяется, уменьшите размер текста или обратитесь в поддержку."
            )

        # Authentication error
        if (
            "401" in message_lower
            or "unauthorized" in message_lower
            or "permissiondenied" in message_lower
        ):
            return (
                "Ошибка авторизации Yandex API. Проверьте ключ доступа и права на использование TTS. "
                "Может потребоваться перезапуск сервера."
            )

        # Voice not available / rejected
        if any(
            marker in message_lower
            for marker in ["voice", "not found", "rejected", "not available"]
        ):
            if "voice" in message_lower:
                return f"Выбранный голос '{voice}' недоступен. Повторите с другим голосом."

        # Unsupported emotion/role for voice
        if "unsupported" in message_lower and "emotion" in message_lower:
            return (
                f"{message} Для premium-голосов используйте role/style вместо emotion: "
                "emotion поддерживается только ограниченным набором v1-голосов."
            )

        role_markers = (
            "unsupported role",
            "unsupported style",
            "style is requested",
            "role is requested",
        )
        if any(marker in message_lower for marker in role_markers):
            normalized_voice = (voice or "").strip().lower()
            supported_roles = sorted(get_supported_roles(normalized_voice))
            if supported_roles and style and style != "default" and style not in supported_roles:
                roles_text = ", ".join(supported_roles)
                logger.info(
                    "Actionable role hint: voice={}, requested_style={}, supported_roles={}",
                    normalized_voice,
                    style,
                    roles_text,
                )
                return (
                    f"{message} Голос '{voice}' не поддерживает role='{style}'. "
                    f"Доступные role: {roles_text}."
                )

        return message

    async def _run_pipeline(
        text: str,
        voice: str,
        format: str,
        sample_rate: str,
        language: str,
        speed: str,
        emotion: str,
        style: str,
        use_ssml: bool,
        volume: float,
        pitch_shift: int,
        voice_ru: str,
        voice_en: str,
        tts_client: TTSProvider,
        request_id: str,
        session_id: str,
        allow_quality_degradation: bool,
    ):
        return await service.pipeline.run(
            text=text,
            voice=voice,
            voice_ru=voice_ru,
            voice_en=voice_en,
            format=format,
            sample_rate=sample_rate,
            language=language,
            speed=speed,
            emotion=emotion,
            style=style,
            use_ssml=use_ssml,
            volume=volume,
            pitch_shift=pitch_shift,
            tts_client=tts_client,
            request_id=request_id,
            session_id=session_id,
            allow_quality_degradation=allow_quality_degradation,
            progress_callback=lambda event: _upsert_progress_state(request_id, event),
        )

    async def _run_pipeline_with_disconnect_guard(
        request: Request,
        request_id: str,
        pipeline_coro,
    ):
        pipeline_task = asyncio.create_task(pipeline_coro)

        while not pipeline_task.done():
            if await request.is_disconnected():
                pipeline_task.cancel()
                try:
                    await pipeline_task
                except asyncio.CancelledError:
                    pass
                _upsert_progress_state(
                    request_id,
                    {
                        "event": "failed",
                        "progress": 100,
                        "error": "client_disconnected",
                        "success": False,
                    },
                )
                raise HTTPException(
                    status_code=499,
                    detail=build_error_detail(499, "Клиент отключился. Синтез остановлен."),
                )
            await asyncio.sleep(0.1)

        return await pipeline_task

    def _schedule_success_tasks(
        background_tasks: BackgroundTasks,
        user_id: int,
        text: str,
        voice: str,
        language: str,
        format: str,
        output_type: str,
        filename: str,
        file_size: int,
        processing_time_ms: int,
    ) -> None:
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

    def _media_type_for_format(format_name: str) -> str:
        return (
            "audio/mpeg"
            if format_name == "mp3"
            else ("audio/wav" if format_name == "lpcm" else "audio/ogg")
        )

    def _render_htmx_result_card_html(context: dict[str, Any]) -> str:
        template_path = service.config.templates_dir / "partials/result_card.html"

        def esc(value: Any) -> str:
            return html_lib.escape(str(value or ""), quote=True)

        warnings_html = ""
        warnings = context.get("warnings") or []
        if warnings:
            warnings_html = "".join(
                f'<li class="rounded-lg border border-amber-400/20 bg-amber-500/10 px-3 py-2">{esc(item)}</li>'
                for item in warnings
                if str(item).strip()
            )

        replacements = {
            "{{ status_label }}": esc(context.get("status_label", "Готово")),
            "{{ title }}": esc(context.get("title", "Синтез завершён")),
            "{{ file_name }}": esc(context.get("file_name", "audio.mp3")),
            "{{ file_url }}": esc(context.get("file_url", "#")),
            "{{ file_mime }}": esc(context.get("file_mime", "audio/mpeg")),
            "{{ display_filename }}": esc(context.get("display_filename", "audio.mp3")),
            "{{ text_preview }}": esc(context.get("text_preview", "")),
            "{{ voice }}": esc(context.get("voice", "—")),
            "{{ language }}": esc(context.get("language", "—")),
            "{{ format }}": esc(context.get("format", "MP3")),
            "{{ processing_time_ms }}": esc(context.get("processing_time_ms", "—")),
            "{{ message }}": esc(context.get("message", "Файл готов")),
            "{{ warnings_html }}": warnings_html,
        }

        try:
            rendered = template_path.read_text(encoding="utf-8")
        except (FileNotFoundError, OSError):
            rendered = """
<article class="rounded-3xl border border-white/10 bg-slate-900/80 p-5 shadow-[0_18px_45px_rgba(2,6,23,0.35)]">
    <div class="flex items-start justify-between gap-4">
        <div>
            <p class="text-[11px] font-semibold uppercase tracking-[0.28em] text-brand-300">{{ status_label }}</p>
            <h4 class="mt-2 text-xl font-semibold text-slate-50">{{ title }}</h4>
            <p class="mt-1 text-sm text-slate-400">{{ display_filename }}</p>
        </div>
        <span class="rounded-full border border-emerald-400/30 bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-100">{{ status_label }}</span>
    </div>
    <p class="mt-4 text-sm leading-6 text-slate-300">{{ message }}</p>
    <div class="mt-4 grid gap-2 rounded-2xl border border-white/10 bg-slate-950/70 p-4 text-sm text-slate-300 sm:grid-cols-2">
        <div><span class="text-slate-500">Файл:</span> {{ file_name }}</div>
        <div><span class="text-slate-500">Голос:</span> {{ voice }}</div>
        <div><span class="text-slate-500">Язык:</span> {{ language }}</div>
        <div><span class="text-slate-500">Формат:</span> {{ format }}</div>
        <div><span class="text-slate-500">Время:</span> {{ processing_time_ms }} ms</div>
    </div>
    <div class="mt-4 rounded-2xl border border-white/10 bg-slate-950/80 p-3">
        <audio controls autoplay preload="metadata" class="w-full" src="{{ file_url }}"></audio>
    </div>
    <div class="mt-4 flex flex-wrap gap-2">
        <a class="inline-flex items-center rounded-xl border border-brand-500/35 bg-brand-500/15 px-3 py-2 text-sm font-semibold text-brand-50 transition-colors duration-200 hover:bg-brand-500/25" href="{{ file_url }}" download>Скачать</a>
        <a class="inline-flex items-center rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-sm font-semibold text-slate-100 transition-colors duration-200 hover:bg-white/10" href="{{ file_url }}" target="_blank" rel="noopener noreferrer">Открыть</a>
    </div>
    <p class="mt-4 text-sm leading-6 text-slate-400">{{ text_preview }}</p>
    <ul class="mt-4 grid gap-2 text-sm text-amber-100">{{ warnings_html }}</ul>
</article>
"""

        for key, value in replacements.items():
            rendered = rendered.replace(key, value)
        return rendered

    @app.post("/synthesize")
    @limiter.limit("10/minute")
    async def synthesize_htmx(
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
        style: str = Form("default"),
        useSsml: bool = Form(False),
        volume: float = Form(0.0),
        pitchShift: int = Form(0),
        requestId: Optional[str] = Form(None),
    ):
        json_response = await synthesize(
            background_tasks=background_tasks,
            request=request,
            text=text,
            voice=voice,
            format=format,
            sampleRate=sampleRate,
            fileName=fileName,
            language=language,
            primaryLanguage=primaryLanguage,
            outputType=outputType,
            voiceRu=voiceRu,
            voiceEn=voiceEn,
            speed=speed,
            emotion=emotion,
            style=style,
            useSsml=useSsml,
            volume=volume,
            pitchShift=pitchShift,
            requestId=requestId,
        )

        payload = json.loads(json_response.body.decode("utf-8")) if json_response.body else {}
        file_name = str(payload.get("file_name") or payload.get("fileName") or "audio.mp3")
        file_url = str(payload.get("file_url") or f"/audio/{file_name}")
        rendered = _render_htmx_result_card_html(
            {
                "status_label": "Готово",
                "title": "Синтез завершён",
                "file_name": file_name,
                "file_url": file_url,
                "file_mime": _media_type_for_format(format),
                "display_filename": file_name,
                "text_preview": (text or "")[:180],
                "voice": voice,
                "language": language,
                "format": format,
                "processing_time_ms": payload.get("processing_time_ms", "—"),
                "message": payload.get("partial_message")
                or payload.get("degradation_message")
                or "Файл готов и доступен для прослушивания.",
                "warnings": payload.get("warnings") or [],
            }
        )

        html_response = HTMLResponse(content=rendered)
        for header_name, header_value in json_response.headers.items():
            if header_name.lower() in {"content-length", "content-type"}:
                continue
            html_response.headers[header_name] = header_value
        return html_response

    @app.post("/synthesize_premium")
    @limiter.limit("10/minute")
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
        style: str = Form("default"),
        useSsml: bool = Form(False),
        volume: float = Form(0.0),
        pitchShift: int = Form(0),
        requestId: Optional[str] = Form(None),
    ):
        request_ctx = await prepare_synthesis_request_context(
            request=request,
            voice=voice,
            language=language,
            voice_ru_override=voiceRu,
            voice_en_override=voiceEn,
            output_type=outputType,
        )
        session_id = request_ctx["session_id"]
        user_id = request_ctx["user_id"]
        start_time = time.time()

        voice_ru = request_ctx["voice_ru"]
        voice_en = request_ctx["voice_en"]
        output_type = request_ctx["output_type"]
        request_id = (requestId or uuid.uuid4().hex[:12]).strip()
        _mark_request_known(request_id)
        _upsert_progress_state(
            request_id,
            {
                "event": "progress",
                "progress": 0,
                "seconds_elapsed": 0,
                "estimated_remaining": 0,
                "chunk_done": 0,
                "total_chunks": 0,
            },
        )
        effective_use_ssml, ssml_auto_enabled = _resolve_effective_ssml(text, useSsml)
        provider_used, tts_client = service.resolve_provider_for_text(text)
        logger.info(
            f"Synthesis: lang={language}, voice={voice}, voice_ru={voice_ru}, voice_en={voice_en}, speed={speed}, emotion={emotion}, style={style}, use_ssml={effective_use_ssml}, ssml_auto={ssml_auto_enabled}, volume={volume}, pitch_shift={pitchShift}, output_type={output_type}, provider_used={provider_used}"
        )

        try:
            (
                output_path,
                filename,
                timed_segments,
                errors,
            ) = await _run_pipeline_with_disconnect_guard(
                request=request,
                request_id=request_id,
                pipeline_coro=_run_pipeline(
                    text=text,
                    voice=voice,
                    format=format,
                    sample_rate=sampleRate,
                    language=language,
                    speed=speed,
                    emotion=emotion,
                    style=style,
                    use_ssml=effective_use_ssml,
                    volume=volume,
                    pitch_shift=pitchShift,
                    voice_ru=voice_ru,
                    voice_en=voice_en,
                    tts_client=tts_client,
                    request_id=request_id,
                    session_id=session_id,
                    allow_quality_degradation=settings.allow_quality_degradation,
                ),
            )
            degradation_reasons = tts_client.pop_degradation_reasons(request_id)
            degradation_reason = serialize_tts_reason_codes(degradation_reasons)
            degradation_message = service.pipeline.build_degradation_message(degradation_reason)
            prepared_segments = service.pipeline._prepare_segments(
                text, language, voice_ru, voice_en
            )
            partial_status = build_partial_synthesis_status(
                total_segments=len(prepared_segments),
                successful_segments=len(timed_segments),
            )

            processing_time_ms = service._elapsed_ms(start_time)
            file_size = output_path.stat().st_size
            logger.info(
                f"Synthesis done: {processing_time_ms}ms | {file_size} bytes | segments={len(timed_segments)} | lang={language} | voice={voice}"
            )
            _upsert_progress_state(
                request_id,
                {
                    "event": "finished",
                    "progress": 100,
                    "seconds_elapsed": max(0, int(processing_time_ms / 1000)),
                    "estimated_remaining": 0,
                    "chunk_done": len(timed_segments),
                    "total_chunks": len(prepared_segments),
                    "success": True,
                },
            )

            _schedule_success_tasks(
                background_tasks=background_tasks,
                user_id=user_id,
                text=text,
                voice=voice,
                language=language,
                format=format,
                output_type=output_type,
                filename=filename,
                file_size=file_size,
                processing_time_ms=processing_time_ms,
            )

            if language == "en-US":
                logger.info(f"Synthesis EN-only: len(text)={len(text)}, voice={voice}")

            media_type = _media_type_for_format(format)
            resp = FileResponse(path=str(output_path), filename=filename, media_type=media_type)
            resp.headers["x-display-filename"] = quote(
                _display_filename(
                    text=text,
                    voice=voice_ru if language == "mixed" else voice,
                    language=language,
                    fmt=format,
                ),
                safe="",
            )
            resp.headers["x-output-type"] = output_type
            resp.headers["x-saved-files-count"] = "1"
            resp.headers["x-partial"] = "true" if bool(errors) else "false"
            resp.headers["x-partial-message"] = quote(partial_status["partial_message"], safe="")
            resp.headers["x-ssml-enabled"] = "true" if effective_use_ssml else "false"
            resp.headers["x-ssml-auto"] = "true" if ssml_auto_enabled else "false"
            resp.headers["x-ultra-intensity"] = settings.ultra_intensity
            resp.headers["x-request-id"] = request_id
            resp.headers["x-degradation-reason"] = quote(degradation_reason, safe="")
            resp.headers["x-degradation-message"] = quote(degradation_message, safe="")
            resp.headers["x-provider-used"] = provider_used
            set_session_cookie(resp, session_id)
            return resp

        except ValidationError as e:
            _upsert_progress_state(
                request_id,
                {"event": "failed", "progress": 100, "error": e.user_message, "success": False},
            )
            raise HTTPException(status_code=400, detail=build_error_detail(400, e.user_message))

        except TTSAppError as e:
            raw_user_error_message = getattr(e, "user_message", str(e))
            user_error_message = _augment_tts_user_message(raw_user_error_message, voice, style)
            await service._log_synthesis_error(
                user_id=user_id,
                text=text,
                start_time=start_time,
                error_message=user_error_message,
            )
            _upsert_progress_state(
                request_id,
                {
                    "event": "failed",
                    "progress": 100,
                    "error": user_error_message,
                    "success": False,
                },
            )
            raise HTTPException(
                status_code=e.http_status,
                detail=build_error_detail(e.http_status, user_error_message),
            )

        except httpx.TimeoutException:
            await service._log_synthesis_error(
                user_id=user_id,
                text=text,
                start_time=start_time,
                error_message="timeout",
            )
            _upsert_progress_state(
                request_id,
                {
                    "event": "failed",
                    "progress": 100,
                    "error": "timeout",
                    "success": False,
                },
            )
            raise HTTPException(
                status_code=504,
                detail=build_error_detail(
                    504,
                    "Превышено время ожидания ответа от Yandex API. Попробуйте уменьшить размер текста или повторить запрос.",
                ),
            )

        except (OSError, IOError) as e:
            error_msg = f"Filesystem error: {e}"
            logger.error(error_msg, exc_info=True)
            await service._log_synthesis_error(
                user_id=user_id,
                text=text,
                start_time=start_time,
                error_message="filesystem",
            )
            _upsert_progress_state(
                request_id,
                {
                    "event": "failed",
                    "progress": 100,
                    "error": "filesystem",
                    "success": False,
                },
            )
            raise HTTPException(
                status_code=500,
                detail=build_error_detail(
                    500,
                    "Ошибка сохранения аудио. Проверьте доступ к диску.",
                ),
            )

        except (ValueError, RuntimeError, OSError) as e:
            error_msg = str(e)
            logger.error(f"Unexpected synthesis error: {error_msg}", exc_info=True)
            await service._log_synthesis_error(
                user_id=user_id,
                text=text,
                start_time=start_time,
                error_message=error_msg,
            )
            _upsert_progress_state(
                request_id,
                {
                    "event": "failed",
                    "progress": 100,
                    "error": error_msg,
                    "success": False,
                },
            )
            if "Нет ключа" in error_msg or "service_account_key" in error_msg:
                raise HTTPException(
                    status_code=503,
                    detail=build_error_detail(
                        503,
                        "Нет ключа Yandex. Добавьте service_account_key.json. Инструкция: YANDEX_KEY_PROMPT.md (скопируй промпт в Yandex GPT / ChatGPT).",
                    ),
                )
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
                    detail=build_error_detail(
                        401,
                        "401 Unauthorized. Проверьте service_account_key.json, folder_id и роль «Пользователь SpeechKit» в каталоге. Подробно: YANDEX_SETUP.md",
                    ),
                )
            raise HTTPException(
                status_code=500,
                detail=build_error_detail(500, f"Ошибка синтеза речи: {error_msg}"),
            )

    @app.post("/synthesize_v2", response_model=SynthesizeV2Response)
    @limiter.limit("10/minute")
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
        style: str = Form("default"),
        useSsml: bool = Form(False),
        volume: float = Form(0.0),
        pitchShift: int = Form(0),
        requestId: Optional[str] = Form(None),
    ):
        request_ctx = await prepare_synthesis_request_context(
            request=request,
            voice=voice,
            language=language,
            voice_ru_override=voiceRu,
            voice_en_override=voiceEn,
            output_type="combined",
        )
        session_id = request_ctx["session_id"]
        user_id = request_ctx["user_id"]
        start_time = time.time()

        voice_ru = request_ctx["voice_ru"]
        voice_en = request_ctx["voice_en"]
        output_type = request_ctx["output_type"]
        request_id = (requestId or uuid.uuid4().hex[:12]).strip()
        _mark_request_known(request_id)
        _upsert_progress_state(
            request_id,
            {
                "event": "progress",
                "progress": 0,
                "seconds_elapsed": 0,
                "estimated_remaining": 0,
                "chunk_done": 0,
                "total_chunks": 0,
            },
        )
        effective_use_ssml, ssml_auto_enabled = _resolve_effective_ssml(text, useSsml)
        provider_used, tts_client = service.resolve_provider_for_text(text)

        try:
            (
                output_path,
                filename,
                timed_segments,
                errors,
            ) = await _run_pipeline_with_disconnect_guard(
                request=request,
                request_id=request_id,
                pipeline_coro=_run_pipeline(
                    text=text,
                    voice=voice,
                    format=format,
                    sample_rate=sampleRate,
                    language=language,
                    speed=speed,
                    emotion=emotion,
                    style=style,
                    use_ssml=effective_use_ssml,
                    volume=volume,
                    pitch_shift=pitchShift,
                    voice_ru=voice_ru,
                    voice_en=voice_en,
                    tts_client=tts_client,
                    request_id=request_id,
                    session_id=session_id,
                    allow_quality_degradation=True,
                ),
            )
            degradation_reasons = tts_client.pop_degradation_reasons(request_id)
            degradation_reason = serialize_tts_reason_codes(degradation_reasons)
            degradation_message = service.pipeline.build_degradation_message(degradation_reason)
            prepared_segments = service.pipeline._prepare_segments(
                text, language, voice_ru, voice_en
            )
            partial_status = build_partial_synthesis_status(
                total_segments=len(prepared_segments),
                successful_segments=len(timed_segments),
            )

            processing_time_ms = service._elapsed_ms(start_time)
            file_size = output_path.stat().st_size
            _upsert_progress_state(
                request_id,
                {
                    "event": "finished",
                    "progress": 100,
                    "seconds_elapsed": max(0, int(processing_time_ms / 1000)),
                    "estimated_remaining": 0,
                    "chunk_done": len(timed_segments),
                    "total_chunks": len(prepared_segments),
                    "success": True,
                },
            )

            _schedule_success_tasks(
                background_tasks=background_tasks,
                user_id=user_id,
                text=text,
                voice=voice,
                language=language,
                format=format,
                output_type=output_type,
                filename=filename,
                file_size=file_size,
                processing_time_ms=processing_time_ms,
            )

            response = build_synthesize_v2_response(
                file_name=filename,
                output_type=output_type,
                timed_segments=timed_segments,
                alignment_map=service.pipeline._compute_word_alignment(timed_segments),
                processing_time_ms=processing_time_ms,
                partial=bool(errors),
                partial_message=partial_status["partial_message"],
            )
            response["warnings"] = errors[:3] if errors else []
            response["ssml_enabled"] = effective_use_ssml
            response["ssml_auto"] = ssml_auto_enabled
            response["request_id"] = request_id
            response["provider_used"] = provider_used
            response["degradation_reason"] = degradation_reason
            response["degradation_message"] = degradation_message
            resp = JSONResponse(content=response)
            resp.headers["x-ultra-intensity"] = settings.ultra_intensity
            resp.headers["x-degradation-message"] = quote(degradation_message, safe="")
            set_session_cookie(resp, session_id)
            return resp

        except ValidationError as e:
            _upsert_progress_state(
                request_id,
                {"event": "failed", "progress": 100, "error": e.user_message, "success": False},
            )
            raise HTTPException(status_code=400, detail=build_error_detail(400, e.user_message))

        except TTSAppError as e:
            user_error_message = _augment_tts_user_message(e.user_message, voice, style)
            await service._log_synthesis_error(
                user_id=user_id,
                text=text,
                start_time=start_time,
                error_message=user_error_message,
            )
            _upsert_progress_state(
                request_id,
                {
                    "event": "failed",
                    "progress": 100,
                    "error": user_error_message,
                    "success": False,
                },
            )
            raise HTTPException(
                status_code=e.http_status,
                detail=build_error_detail(e.http_status, user_error_message),
            )

        except (ValueError, RuntimeError, OSError) as e:
            logger.error(f"synthesize_v2 unexpected error: {e}", exc_info=True)
            await service._log_synthesis_error(
                user_id=user_id,
                text=text,
                start_time=start_time,
                error_message=str(e),
            )
            _upsert_progress_state(
                request_id,
                {"event": "failed", "progress": 100, "error": str(e), "success": False},
            )
            raise HTTPException(
                status_code=500,
                detail=build_error_detail(500, "Internal server error"),
            )

    @app.get("/api/voice-preview/{voice_id}")
    async def voice_preview(voice_id: str, language: str = Query("ru-RU")):
        """Generate a short voice preview (5-second sample)"""
        try:
            ensure_preview_language(language)

            normalized_voice = service.voice_manager.get_voice_for_language(voice_id, language)

            preview_texts = {
                "ru-RU": "Привет! Это образец моего голоса. Как вам звучание?",
                "en-US": "Hello! This is a sample of my voice. How do you like it?",
            }

            sample_text = preview_texts.get(language, preview_texts["ru-RU"])

            output_path, _, _, _ = await service.pipeline.run(
                text=sample_text,
                voice=normalized_voice,
                voice_ru=normalized_voice,
                voice_en=normalized_voice,
                format="mp3",
                sample_rate="48000",
                language=language,
                speed="1.0",
                emotion="neutral",
                tts_client=service.resolve_provider_for_text(sample_text)[1],
            )

            return FileResponse(
                path=str(output_path),
                filename=f"preview_{normalized_voice}.mp3",
                media_type="audio/mpeg",
                headers={"Cache-Control": "public, max-age=3600"},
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
            raise HTTPException(status_code=500, detail="Не удалось создать превью голоса.")

import asyncio
import time
from collections import defaultdict, deque
from typing import Any, Optional

import httpx
from fastapi import BackgroundTasks, Form, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from .database import async_log_synthesis, async_save_audio_file
from .exceptions import TTSAppError, ValidationError
from .http_presenters import build_error_detail, build_synthesize_v2_response
from .http_session import prepare_synthesis_request_context, set_session_cookie
from .http_validation import ensure_preview_language
from .settings import settings
from .voice_roles import get_supported_roles


def register_synth_routes(app, service: Any) -> None:
    rate_limit_lock = asyncio.Lock()
    rate_limit_hits = defaultdict(deque)

    def _rate_limit_key(request: Request) -> str:
        forwarded_for = request.headers.get("x-forwarded-for", "").strip()
        client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else ""
        if not client_ip:
            client_ip = request.client.host if request.client else "unknown"
        return f"{request.url.path}:{client_ip}"

    async def _enforce_rate_limit(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return

        now = time.monotonic()
        window_seconds = max(1, int(settings.rate_limit_window))
        max_requests = max(1, int(settings.rate_limit_requests))
        key = _rate_limit_key(request)

        async with rate_limit_lock:
            hits = rate_limit_hits[key]
            while hits and now - hits[0] > window_seconds:
                hits.popleft()

            if len(hits) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - hits[0])))
                logger.warning(
                    "Synthesis rate limit triggered: key={}, requests={}, window={}s",
                    key,
                    max_requests,
                    window_seconds,
                )
                raise HTTPException(
                    status_code=429,
                    detail=build_error_detail(
                        429,
                        "Слишком много запросов на синтез. Подождите несколько секунд и повторите попытку.",
                    ),
                    headers={"Retry-After": str(retry_after)},
                )

            hits.append(now)

    def _augment_tts_user_message(message: str, voice: str, style: str) -> str:
        if not message:
            return message

        message_lower = message.lower()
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
        pitch_shift: int,
        voice_ru: str,
        voice_en: str,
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
            pitch_shift=pitch_shift,
        )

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

    @app.post("/synthesize_premium")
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
        pitchShift: int = Form(0),
    ):
        await _enforce_rate_limit(request)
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
        logger.info(
            f"Synthesis: lang={language}, voice={voice}, voice_ru={voice_ru}, voice_en={voice_en}, speed={speed}, emotion={emotion}, style={style}, use_ssml={useSsml}, pitch_shift={pitchShift}, output_type={output_type}"
        )

        try:
            output_path, filename, timed_segments = await _run_pipeline(
                text=text,
                voice=voice,
                format=format,
                sample_rate=sampleRate,
                language=language,
                speed=speed,
                emotion=emotion,
                style=style,
                use_ssml=useSsml,
                pitch_shift=pitchShift,
                voice_ru=voice_ru,
                voice_en=voice_en,
            )

            processing_time_ms = service._elapsed_ms(start_time)
            file_size = output_path.stat().st_size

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

            media_type = _media_type_for_format(format)
            resp = FileResponse(path=str(output_path), filename=filename, media_type=media_type)
            resp.headers["x-output-type"] = output_type
            resp.headers["x-saved-files-count"] = "1"
            set_session_cookie(resp, session_id)
            return resp

        except ValidationError as e:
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

    @app.post("/synthesize_v2")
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
        pitchShift: int = Form(0),
    ):
        await _enforce_rate_limit(request)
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

        try:
            output_path, filename, timed_segments = await _run_pipeline(
                text=text,
                voice=voice,
                format=format,
                sample_rate=sampleRate,
                language=language,
                speed=speed,
                emotion=emotion,
                style=style,
                use_ssml=useSsml,
                pitch_shift=pitchShift,
                voice_ru=voice_ru,
                voice_en=voice_en,
            )

            processing_time_ms = service._elapsed_ms(start_time)
            file_size = output_path.stat().st_size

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
            )
            resp = JSONResponse(content=response)
            set_session_cookie(resp, session_id)
            return resp

        except ValidationError as e:
            raise HTTPException(status_code=400, detail=build_error_detail(400, e.user_message))

        except TTSAppError as e:
            user_error_message = _augment_tts_user_message(e.user_message, voice, style)
            await service._log_synthesis_error(
                user_id=user_id,
                text=text,
                start_time=start_time,
                error_message=user_error_message,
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

            output_path, _, _ = await service.pipeline.run(
                text=sample_text,
                voice=normalized_voice,
                voice_ru=normalized_voice,
                voice_en=normalized_voice,
                format="mp3",
                sample_rate="48000",
                language=language,
                speed="1.0",
                emotion="neutral",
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

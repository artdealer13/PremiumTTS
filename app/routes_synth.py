import time
import re
from typing import Any, Optional, Tuple
from urllib.parse import quote
from datetime import datetime

import httpx
from fastapi import BackgroundTasks, Form, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from .database import async_log_synthesis, async_save_audio_file
from .exceptions import TTSAppError, ValidationError
from .http_presenters import build_error_detail, build_synthesize_v2_response
from .http_session import prepare_synthesis_request_context, set_session_cookie
from .http_validation import ensure_preview_language
from .voice_roles import get_supported_roles
from .middleware.rate_limit import limiter
from .services.synthesis_engine import build_partial_synthesis_status


AUTO_SSML_CHARS_THRESHOLD = 300


def register_synth_routes(app, service: Any) -> None:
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
        auto_enabled = (not use_ssml) and text_len > AUTO_SSML_CHARS_THRESHOLD
        return use_ssml or auto_enabled, auto_enabled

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
        pitchShift: int = Form(0),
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
        effective_use_ssml, ssml_auto_enabled = _resolve_effective_ssml(text, useSsml)
        logger.info(
            f"Synthesis: lang={language}, voice={voice}, voice_ru={voice_ru}, voice_en={voice_en}, speed={speed}, emotion={emotion}, style={style}, use_ssml={effective_use_ssml}, ssml_auto={ssml_auto_enabled}, pitch_shift={pitchShift}, output_type={output_type}"
        )

        try:
            output_path, filename, timed_segments, errors = await _run_pipeline(
                text=text,
                voice=voice,
                format=format,
                sample_rate=sampleRate,
                language=language,
                speed=speed,
                emotion=emotion,
                style=style,
                use_ssml=effective_use_ssml,
                pitch_shift=pitchShift,
                voice_ru=voice_ru,
                voice_en=voice_en,
            )
            prepared_segments = service.pipeline._prepare_segments(
                text, language, voice_ru, voice_en
            )
            partial_status = build_partial_synthesis_status(
                total_segments=len(prepared_segments),
                successful_segments=len(timed_segments),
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
        pitchShift: int = Form(0),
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
        effective_use_ssml, ssml_auto_enabled = _resolve_effective_ssml(text, useSsml)

        try:
            output_path, filename, timed_segments, errors = await _run_pipeline(
                text=text,
                voice=voice,
                format=format,
                sample_rate=sampleRate,
                language=language,
                speed=speed,
                emotion=emotion,
                style=style,
                use_ssml=effective_use_ssml,
                pitch_shift=pitchShift,
                voice_ru=voice_ru,
                voice_en=voice_en,
            )
            prepared_segments = service.pipeline._prepare_segments(
                text, language, voice_ru, voice_en
            )
            partial_status = build_partial_synthesis_status(
                total_segments=len(prepared_segments),
                successful_segments=len(timed_segments),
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
                partial=bool(errors),
                partial_message=partial_status["partial_message"],
            )
            response["warnings"] = errors[:3] if errors else []
            response["ssml_enabled"] = effective_use_ssml
            response["ssml_auto"] = ssml_auto_enabled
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

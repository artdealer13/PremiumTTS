"""Synthesis engine service: provider calls and failure handling."""

from __future__ import annotations

import asyncio
import inspect
import random
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from loguru import logger

from ..exceptions import SynthesisError, YandexAPIError, YandexAuthError, YandexRateLimitError
from ..tts_providers import TTSProvider
from ..yandex_client import resolve_adaptive_segment_params


def build_partial_synthesis_status(
    *,
    total_segments: int,
    successful_segments: int,
) -> Dict[str, Any]:
    """Build stable partial synthesis status for API responses."""
    is_partial = total_segments > 0 and successful_segments < total_segments
    partial_message = (
        f"Частичный синтез: удалось синтезировать {successful_segments} из {total_segments} сегментов"
        if is_partial
        else ""
    )
    return {
        "partial": is_partial,
        "partial_message": partial_message,
    }


async def synthesize_segments(
    *,
    segments: List[Dict[str, Any]],
    voice: str,
    voice_ru: str,
    voice_en: str,
    format: str,
    sample_rate: str,
    language: str,
    iam_token: str,
    folder_id: str,
    speed: str,
    emotion: str,
    style: str,
    use_ssml: bool,
    pitch_shift: int,
    volume: float,
    yandex_client: TTSProvider,
    audio_processor: Any,
    provider_semaphore: asyncio.Semaphore,
    synthesis_batch_size: int,
    request_id: str,
    session_id: str = "",
    allow_quality_degradation: bool = True,
    progress_callback: Optional[Callable[[Dict[str, Any]], Any]] = None,
    synthesis_started_at: float = 0.0,
) -> Tuple[List[bytes], List[str], List[Dict[str, Any]]]:
    """Synthesize text segments in batches and return audio chunks with timing."""
    batch_size = synthesis_batch_size if len(segments) > 10 else len(segments)
    audio_chunks: List[bytes] = []
    errors: List[str] = []
    timed_segments: List[Dict[str, Any]] = []
    current_time_ms = 0
    pause_ms = 100 if len(segments) > 10 else 50

    async def _emit_progress(event: Dict[str, Any]) -> None:
        if progress_callback is None:
            return
        maybe_awaitable = progress_callback(event)
        if inspect.isawaitable(maybe_awaitable):
            await maybe_awaitable

    async def _call_provider(
        text: str,
        seg_voice: str,
        seg_language: str,
        seg_speed: str,
        seg_pitch_shift: int,
        seg_mode: str,
        segment_index: int,
    ) -> bytes:
        last_error: Optional[BaseException] = None
        max_rate_limit_attempts = 3
        for rate_limit_attempt in range(max_rate_limit_attempts):
            async with provider_semaphore:
                if seg_language == "en-US":
                    logger.info(
                        f"[EN] synthesize start: voice={seg_voice}, text_len={len(text)}, "
                        f"mode={seg_mode}, speed={seg_speed}, pitch_shift={seg_pitch_shift}"
                    )
                elif seg_language == "ru-RU":
                    logger.info(
                        f"[RU] synthesize start: voice={seg_voice}, text_len={len(text)}, "
                        f"mode={seg_mode}, speed={seg_speed}, pitch_shift={seg_pitch_shift}"
                    )

                started_at = time.perf_counter()
                try:
                    synthesize_robust = getattr(yandex_client, "synthesize_robust", None)
                    if inspect.iscoroutinefunction(synthesize_robust):
                        audio_data = await synthesize_robust(
                            text=text,
                            voice=seg_voice,
                            language=seg_language,
                            format=format if format != "oggopus" else "oggopus",
                            sample_rate=sample_rate,
                            folder_id=folder_id,
                            iam_token=iam_token,
                            speed=seg_speed,
                            emotion=emotion,
                            style=style,
                            use_ssml=use_ssml,
                            pitch_shift=seg_pitch_shift,
                            volume=volume,
                            request_id=f"{request_id}-{segment_index}",
                            session_id=session_id,
                            allow_quality_degradation=allow_quality_degradation,
                        )
                    else:
                        audio_data = await yandex_client.synthesize_with_retry(
                            text,
                            seg_voice,
                            seg_language,
                            format if format != "oggopus" else "oggopus",
                            sample_rate,
                            folder_id,
                            iam_token,
                            seg_speed,
                            emotion,
                            style,
                            use_ssml,
                            seg_pitch_shift,
                            volume,
                        )
                    if seg_language == "en-US":
                        elapsed = time.perf_counter() - started_at
                        logger.info(
                            f"[EN] synthesize success: {len(audio_data)} bytes, "
                            f"voice={seg_voice}, took={elapsed:.2f}s, mode={seg_mode}, "
                            f"speed={seg_speed}, pitch_shift={seg_pitch_shift}"
                        )
                    return audio_data
                except YandexRateLimitError as exc:
                    last_error = exc
                    if rate_limit_attempt >= max_rate_limit_attempts - 1:
                        if seg_language == "en-US":
                            logger.error(
                                f"[EN] synthesize failed: {type(exc).__name__}: {exc}, "
                                f"voice={seg_voice}"
                            )
                        raise

                    delay_seconds = (0.8 * (2**rate_limit_attempt)) + random.uniform(0.0, 0.5)
                    logger.warning(
                        "[SEGMENT:{}] rate limit hit (attempt {}/{}), retrying after {:.2f}s",
                        segment_index,
                        rate_limit_attempt + 1,
                        max_rate_limit_attempts,
                        delay_seconds,
                    )
                    await asyncio.sleep(delay_seconds)
                except Exception as e:
                    if seg_language == "en-US":
                        logger.error(
                            f"[EN] synthesize failed: {type(e).__name__}: {e}, "
                            f"voice={seg_voice}"
                        )
                    raise

        if last_error is not None:
            raise last_error

        raise YandexAPIError("Unexpected provider retry state")

    for start in range(0, len(segments), batch_size):
        batch = segments[start : start + batch_size]
        tasks = []
        for seg in batch:
            segment_index = start + len(tasks)
            seg_voice = (
                voice_ru
                if seg["language"] == "ru-RU"
                else voice_en
                if language == "mixed"
                else voice
            )
            seg_speed, seg_pitch_shift, seg_mode = resolve_adaptive_segment_params(
                text=seg["text"],
                base_speed=speed,
                base_pitch_shift=pitch_shift,
                role=style,
            )
            logger.info(
                "[SEGMENT:{}] adaptive params: lang={}, mode={}, speed={}, pitch_shift={}",
                segment_index,
                seg["language"],
                seg_mode,
                seg_speed,
                seg_pitch_shift,
            )
            tasks.append(
                _call_provider(
                    seg["text"],
                    seg_voice,
                    seg["language"],
                    seg_speed,
                    seg_pitch_shift,
                    seg_mode,
                    segment_index,
                )
            )

        results = await asyncio.gather(*tasks, return_exceptions=True)
        for i, res in enumerate(results):
            done_chunks_before = len(audio_chunks) + len(errors)
            if isinstance(res, BaseException):
                msg = getattr(res, "user_message", "") or str(res) or res.__class__.__name__
                logger.error(f"Synthesis failed for segment '{batch[i]['text'][:50]}...': {msg}")
                errors.append(msg)
                done_chunks = done_chunks_before + 1
                total_chunks = max(len(segments), 1)
                elapsed = max(0, int(time.perf_counter() - synthesis_started_at))
                avg_per_chunk = elapsed / max(done_chunks, 1)
                remaining = max(0, int(round(avg_per_chunk * (total_chunks - done_chunks))))
                progress = int(round((done_chunks / total_chunks) * 100))
                await _emit_progress(
                    {
                        "event": "chunk_done",
                        "request_id": request_id,
                        "chunk_done": done_chunks,
                        "total_chunks": total_chunks,
                        "success": False,
                        "error": msg[:300],
                    }
                )
                await _emit_progress(
                    {
                        "event": "progress",
                        "request_id": request_id,
                        "progress": progress,
                        "seconds_elapsed": elapsed,
                        "estimated_remaining": remaining,
                        "chunk_done": done_chunks,
                        "total_chunks": total_chunks,
                    }
                )
            elif res and len(res) > 0:
                audio_chunks.append(res)
                duration_ms = await audio_processor.get_chunk_duration_ms_async(res, format)
                end_time_ms = current_time_ms + duration_ms
                timed_segments.append(
                    {
                        "text": batch[i]["text"],
                        "language": batch[i]["language"],
                        "start_ms": current_time_ms,
                        "end_ms": end_time_ms,
                    }
                )
                current_time_ms = end_time_ms + pause_ms
                done_chunks = done_chunks_before + 1
                total_chunks = max(len(segments), 1)
                elapsed = max(0, int(time.perf_counter() - synthesis_started_at))
                avg_per_chunk = elapsed / max(done_chunks, 1)
                remaining = max(0, int(round(avg_per_chunk * (total_chunks - done_chunks))))
                progress = int(round((done_chunks / total_chunks) * 100))
                await _emit_progress(
                    {
                        "event": "chunk_done",
                        "request_id": request_id,
                        "chunk_done": done_chunks,
                        "total_chunks": total_chunks,
                        "success": True,
                    }
                )
                await _emit_progress(
                    {
                        "event": "progress",
                        "request_id": request_id,
                        "progress": progress,
                        "seconds_elapsed": elapsed,
                        "estimated_remaining": remaining,
                        "chunk_done": done_chunks,
                        "total_chunks": total_chunks,
                    }
                )
            else:
                logger.warning(f"Empty audio chunk for segment {i}")

    return audio_chunks, errors, timed_segments


def map_errors_to_exception(errors: List[str]) -> None:
    """Map provider errors to typed synthesis exceptions with user-friendly messages."""
    if not errors:
        return

    first = (errors[0] or "").lower()

    # 401/403 — Authentication issues
    if "401" in first or "unauthorized" in first or "permissiondenied" in first:
        user_msg = (
            "Ошибка авторизации Yandex API. Проверьте ключ доступа и права на использование TTS. "
            "Может потребоваться перезапуск сервера."
        )
        raise YandexAuthError(f"Synthesis failed - no audio chunks generated. {user_msg}")

    # 429 — Rate limit
    if "429" in first or "too many requests" in first or "rate limit" in first:
        user_msg = (
            "Слишком много запросов к Yandex API. Подождите 30-60 секунд и повторите. "
            "Если проблема сохраняется, уменьшите размер текста или обратитесь в поддержку."
        )
        raise YandexRateLimitError(f"Synthesis failed - no audio chunks generated. {user_msg}")

    # VOICE_REJECTED — Voice not available
    if "voice" in first and (
        "not found" in first or "rejected" in first or "not available" in first
    ):
        user_msg = (
            f"Выбранный голос недоступен. Повторите попытку с другим голосом. "
            f"Детали: {errors[0]}"
        )
        raise SynthesisError(f"Synthesis failed - no audio chunks generated. {user_msg}")

    # Generic API error
    if "tts api error" in first:
        raise YandexAPIError(f"Synthesis failed - no audio chunks generated. Причина: {errors[0]}")

    # Fallback for unknown errors
    raise SynthesisError(
        "Synthesis failed - no audio chunks generated. "
        f"Причина: {errors[0]}. Проверьте ключ/права Yandex и выбранные голоса."
    )


def handle_partial_synthesis_errors(
    *,
    errors: List[str],
    total_segments: int,
    successful_segments: int,
    map_errors: Callable[[List[str]], None] = map_errors_to_exception,
) -> None:
    """Log partial synthesis outcomes and keep successful audio available.

    When some segments succeed:
    - Log details about failures and continue (graceful degradation)

    When all segments fail:
    - Map errors to exception and raise
    """
    if not errors:
        return

    failed_segments = len(errors)
    error_ratio = len(errors) / total_segments if total_segments > 0 else 0.0

    # Collect error summary by type
    error_summary = {}
    for err in errors:
        err_type = "unknown"
        err_lower = (err or "").lower()
        if "429" in err_lower or "rate limit" in err_lower:
            err_type = "rate_limit"
        elif "401" in err_lower or "unauthorized" in err_lower:
            err_type = "auth"
        elif "voice" in err_lower and "not found" in err_lower:
            err_type = "voice_rejected"
        elif "timeout" in err_lower:
            err_type = "timeout"
        error_summary[err_type] = error_summary.get(err_type, 0) + 1

    error_summary_str = ", ".join(f"{k}:{v}" for k, v in sorted(error_summary.items()))

    message = (
        f"Partial synthesis: {successful_segments}/{total_segments} OK, "
        f"{failed_segments} failed ({error_ratio:.0%}). "
        f"Errors: [{error_summary_str}]. "
        f"Returning available audio."
    )

    if successful_segments > 0:
        # Graceful degradation — return whatever we have
        if error_ratio > 0.5:
            logger.error(message)
        else:
            logger.warning(message)
        return

    # All segments failed — escalate
    logger.error(f"{message} No audio available, raising exception.")
    map_errors(errors)


async def resolve_provider_context(
    *,
    yandex_client: TTSProvider,
    folder_id: str,
) -> Tuple[str, str]:
    """Resolve IAM token and folder id for provider calls."""
    needs_access_token = getattr(yandex_client, "needs_access_token", True)
    iam_token = await yandex_client.get_iam_token() if needs_access_token else ""
    return iam_token, folder_id or ""

from typing import Dict, Any, List


_ERROR_CODE_MAP = {
    400: "VALIDATION_ERROR",
    401: "YANDEX_AUTH",
    429: "YANDEX_RATE_LIMIT",
    499: "CLIENT_DISCONNECTED",
    500: "SYNTHESIS_INTERNAL",
    502: "YANDEX_UPSTREAM",
    503: "YANDEX_UNAVAILABLE",
    504: "YANDEX_TIMEOUT",
}


def build_error_detail(status: int, message: str) -> Dict[str, str]:
    """Map HTTP status to structured error payload."""
    return {"code": _ERROR_CODE_MAP.get(status, "SYNTHESIS_ERROR"), "message": message}


def build_cleanup_response(
    deleted_audio_count: int,
    deleted_temp_count: int,
    deleted_audio_size: int,
    deleted_temp_size: int,
) -> Dict[str, object]:
    """Build stable response payload for cleanup endpoints."""
    deleted_count = deleted_audio_count + deleted_temp_count
    deleted_size = deleted_audio_size + deleted_temp_size
    deleted_size_mb = deleted_size / 1024 / 1024

    return {
        "status": "success",
        "deleted_count": deleted_count,
        "deleted_audio_count": deleted_audio_count,
        "deleted_temp_count": deleted_temp_count,
        "deleted_size_mb": f"{deleted_size_mb:.1f}",
        "message": f"Удалено {deleted_count} файлов ({deleted_size_mb:.1f} MB)",
    }


def build_synthesize_v2_response(
    file_name: str,
    output_type: str,
    timed_segments: List[Dict[str, Any]],
    alignment_map: List[Dict[str, Any]],
    processing_time_ms: int,
    partial: bool = False,
    partial_message: str = "",
) -> Dict[str, Any]:
    """Build stable JSON payload for /synthesize_v2."""
    return {
        "status": "success",
        "file_url": f"/audio/{file_name}",
        "file_name": file_name,
        "output_type": output_type,
        "partial": partial,
        "partial_message": partial_message,
        "segments": timed_segments,
        "alignment_map": alignment_map,
        "processing_time_ms": processing_time_ms,
    }

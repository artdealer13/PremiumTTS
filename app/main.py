"""
Magnolia Studio — веб-приложение для подготовки текста и синтеза речи.
Курсовая работа. Специальность 09.02.07.
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
from html import escape
from pathlib import Path
import re
import subprocess
import tempfile
import time
from typing import Optional

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .yandex_client import synthesize_v3
from .config import settings, _TTS_CHAR_LIMIT
from .database import (
    init_db, save_record, get_history, search_history,
    clear_history, delete_record,
    log_operation, get_recent_log, get_stats,
    get_recent_errors,
)

logging.basicConfig(level=logging.INFO)
_log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
AUDIO_DIR = STATIC_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
ENV_PATH = BASE_DIR / ".env"


def _env_update(updates: dict[str, str]) -> None:
    """Update specific keys in .env, preserving all other lines and comments."""
    lines: list[str] = []
    written: set[str] = set()

    if ENV_PATH.exists():
        for raw in ENV_PATH.read_text(encoding="utf-8").splitlines():
            stripped = raw.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                key = stripped.partition("=")[0].strip().upper()
                if key in updates:
                    lines.append(f"{key}={updates[key]}")
                    written.add(key)
                else:
                    lines.append(raw)
            else:
                lines.append(raw)

    for key, val in updates.items():
        if key not in written:
            lines.append(f"{key}={val}")

    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


init_db()

SUPPORTED_VOICES = [
    {"id": "lera", "label": "Лера (женский)", "roles": ["neutral", "friendly"]},
    {"id": "dacha", "label": "Даша (женский)", "roles": ["neutral", "friendly"]},
    {"id": "alexander", "label": "Александр (мужской)", "roles": ["neutral", "good"]},
    {"id": "philip", "label": "Филипп (мужской)", "roles": ["neutral", "friendly"]},
    {"id": "ermil", "label": "Ермил (мужской)", "roles": ["neutral"]},
]
SUPPORTED_VOICE_IDS = {item["id"] for item in SUPPORTED_VOICES}
SUPPORTED_ROLES_BY_VOICE = {item["id"]: set(item["roles"]) for item in SUPPORTED_VOICES}
VOICE_LABELS = {item["id"]: item["label"].split(" (", 1)[0] for item in SUPPORTED_VOICES}
ROLE_LABELS = {
    "neutral": "Нейтральный",
    "friendly": "Дружелюбный",
    "good": "Позитивный",
}

app = FastAPI(title="Magnolia Studio")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@app.get("/health")
async def health():
    """Проверка работоспособности: доступны ли API-ключи и база данных."""
    from .yandex_client import TTS_URL
    import httpx

    speechkit_reachable = None
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(TTS_URL)
        speechkit_reachable = resp.status_code == 405
    except Exception:
        speechkit_reachable = False

    return {
        "status": "ok",
        "api_key_set": bool(settings.yandex_api_key),
        "folder_id_set": bool(settings.yandex_folder_id),
        "speechkit_reachable": speechkit_reachable,
    }


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {"voices": SUPPORTED_VOICES})


@app.get("/lab")
async def lab():
    """Старые ссылки на AI Lab ведут на главную."""
    return RedirectResponse(url="/", status_code=303)


@app.get("/setup", response_class=HTMLResponse)
async def setup_page(request: Request):
    """Настройки в .env. Редирект на главную."""
    return RedirectResponse(url="/", status_code=303)


@app.post("/setup/save", response_class=HTMLResponse)
async def setup_save():
    """Настройки в .env. Этот эндпоинт отключен."""
    return RedirectResponse(url="/", status_code=303)


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    """Админ-панель отключена. Редирект на главную."""
    return RedirectResponse(url="/", status_code=303)


def _enrich_history_items(items: list[dict]) -> list[dict]:
    """Добавляет поле audio_url к каждой записи истории."""
    for it in items:
        fp = it.get("file_path")
        name = Path(fp).name if fp else None
        it["audio_url"] = f"/static/audio/{name}" if name else None
        it["text"] = it.get("text_preview")
    return items


@app.get("/history", response_class=HTMLResponse)
async def history(request: Request, q: str = ""):
    try:
        raw = search_history(q) if q.strip() else get_history()
        items = _enrich_history_items(raw)
        return templates.TemplateResponse(
            request, "history.html", {"matches": items, "query": q}
        )
    except Exception as exc:
        _log.error("Ошибка загрузки истории: %s", exc)
        return templates.TemplateResponse(
            request, "history.html", {"error": str(exc), "matches": [], "query": ""}
        )


@app.get("/history/export.csv")
async def history_export_csv():
    """Экспорт всей истории синтезов в CSV-файл."""
    items = get_history(limit=10_000)
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=["id", "ts", "text_preview", "voice", "role", "file_path"],
        extrasaction="ignore",
    )
    writer.writeheader()
    writer.writerows(items)
    csv_bytes = buf.getvalue().encode("utf-8-sig")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=magnolia_history.csv"},
    )


@app.get("/stats", response_class=HTMLResponse)
async def stats(request: Request):
    """Статистика отключена. Редирект на главную."""
    return RedirectResponse(url="/", status_code=303)


@app.delete("/history/clear")
async def history_clear():
    try:
        filenames = clear_history()
        for fn in filenames:
            try:
                p = _safe_audio_file_path(fn)
                if p.exists():
                    p.unlink()
            except Exception:
                _log.exception("Не удалось удалить файл %s", fn)
        log_operation("очистка истории", "успех", details=f"удалено {len(filenames)} файлов")
        return {"status": "ok", "deleted": len(filenames)}
    except Exception as exc:
        _log.error("Failed to clear history: %s", exc)
        return {"status": "error", "error": str(exc)}


@app.delete("/history/{record_id}")
async def history_delete(record_id: int):
    try:
        fn = delete_record(record_id)
        if fn:
            p = _safe_audio_file_path(fn)
            if p.exists():
                p.unlink()
        log_operation("удаление записи", "успех", details=f"id={record_id}")
        return {"status": "ok", "deleted": bool(fn)}
    except Exception as exc:
        _log.error("Failed to delete history record %s: %s", record_id, exc)
        return {"status": "error", "error": str(exc)}


def _result_fragment(
    text: str,
    audio_url: str,
    ssml: str,
    voice: str = "auto",
    role: str = "",
    speed: float | None = None,
    auto_tuned: bool = False,
) -> str:
    return templates.get_template("result.html").render(
        {
            "audio_url": audio_url,
            "text_preview": text,
            "ssml": ssml,
            "voice": voice,
            "voice_label": VOICE_LABELS.get(voice, voice),
            "role": role,
            "role_label": ROLE_LABELS.get(role, role),
            "speed": speed,
            "auto_tuned": auto_tuned,
            "token_count": None,
        }
    )


def _chunk_text(text: str, limit: int = 180) -> list[str]:
    """Разбивает длинный текст на блоки, безопасные для передачи в TTS."""
    if not text:
        return []
    pieces: list[str] = []
    for block in re.split(r"(?<=[.!?…\n])\s+", text):
        block = block.strip()
        if not block:
            continue
        if len(block) <= limit:
            pieces.append(block)
            continue
        start = 0
        while start < len(block):
            pieces.append(block[start:start + limit])
            start += limit
    merged: list[str] = []
    buf = ""
    for p in pieces:
        if buf and len(buf) + 1 + len(p) <= limit:
            buf = buf + " " + p
        else:
            if buf:
                merged.append(buf)
            buf = p
    if buf:
        merged.append(buf)
    return merged


def _concat_mp3_parts(parts: list[bytes]) -> bytes:
    """Склеивает MP3-фрагменты через ffmpeg с перекодированием для корректного заголовка длительности."""
    valid_parts = [p for p in parts if p]
    if not valid_parts:
        return b""
    if len(valid_parts) == 1:
        return valid_parts[0]

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        list_file = tmp_path / "parts.txt"
        out_file = tmp_path / "output.mp3"

        lines = []
        for i, data in enumerate(valid_parts):
            p = tmp_path / f"part_{i:04d}.mp3"
            p.write_bytes(data)
            lines.append(f"file '{p.as_posix()}'")
        list_file.write_text("\n".join(lines), encoding="utf-8")

        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error",
             "-f", "concat", "-safe", "0", "-i", str(list_file),
             "-c:a", "libmp3lame", "-q:a", "0",
             str(out_file), "-y"],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg concat failed: {result.stderr.strip() or result.stdout.strip()}")

        return out_file.read_bytes()


def _safe_audio_file_path(raw_path: str) -> Path:
    """Return a safe file path under AUDIO_DIR or raise ValueError."""
    candidate_name = Path(raw_path).name
    if not candidate_name:
        raise ValueError("Invalid audio file name")
    resolved = (AUDIO_DIR / candidate_name).resolve()
    audio_root = AUDIO_DIR.resolve()
    if resolved.parent != audio_root:
        raise ValueError("Unsafe audio file path")
    return resolved


def _validate_voice_role(voice: str, role: str) -> None:
    if role and not voice:
        raise ValueError("Role requires explicit voice")
    if not voice:
        return
    if voice not in SUPPORTED_VOICE_IDS:
        raise ValueError(f"Unsupported voice: {voice}")
    if role and role not in SUPPORTED_ROLES_BY_VOICE.get(voice, set()):
        raise ValueError(f"Unsupported role '{role}' for voice '{voice}'")


@app.post("/synthesize")
async def synthesize(
    request: Request,
    text: str = Form(""),
    voice: str = Form(""),
    role: str = Form(""),
    speed: float = Form(1.0),
    file: Optional[UploadFile] = File(None),
):
    try:
        if file and file.filename:
            raw_bytes = await file.read()
            try:
                text = raw_bytes.decode("utf-8").strip()
            except UnicodeDecodeError:
                text = raw_bytes.decode("cp1251", errors="replace").strip()
            _log.info("Загружен файл %s, длина %d символов", file.filename, len(text))

        text = (text or "").strip()
        voice = voice.strip()
        role = role.strip()
        speed = max(0.7, min(1.3, float(speed)))

        if not text:
            raise ValueError("Нет текста для синтеза. Введите текст или загрузите файл.")

        _validate_voice_role(voice, role)

        if len(text) > 2000:
            return HTMLResponse(
                content=f'<div class="text-red-500">Текст слишком длинный ({len(text)} символов). Максимум — 2000.</div>',
                status_code=400,
            )

        cache_key = hashlib.md5(f"{text}{voice}{role}".encode()).hexdigest()[:16]
        cached_path = AUDIO_DIR / f"{cache_key}.mp3"
        if cached_path.exists():
            _log.info("Cache hit: key=%s, returning %s", cache_key, cached_path.name)
            out_bytes = cached_path.read_bytes()
            if request.headers.get("hx-request") == "true":
                audio_url = f"/static/audio/{cached_path.name}"
                return HTMLResponse(content=_result_fragment(text, audio_url, text, voice=voice or "auto"))
            return Response(content=out_bytes, media_type="audio/mpeg")

        _log.info("Запрос: голос=%s, длина=%d", voice or "авто", len(text))

        # ════ YANDEX СИНТЕЗ ════
        yandex_voice = voice or "lera"
        yandex_role = role or "neutral"
        yandex_speed = speed

        segments: list[dict] = []
        for p in _chunk_text(text, limit=800):
            segments.append({
                "text": p,
                "voice": yandex_voice,
                "role": yandex_role,
                "speed": yandex_speed,
                "pitch_shift": 0,
            })

        audio_parts: list[bytes] = []
        appended_any = False

        for segment in segments:
            if segment.get("type") == "silence" or segment.get("silence_ms"):
                continue

            seg_text = segment.get("text", "")
            if not seg_text:
                continue

            seg_voice = segment.get("voice", voice or "lera")
            seg_role = segment.get("role", role or "neutral")
            seg_speed = segment.get("speed", 1.0)
            seg_pitch = int(segment.get("pitch_shift", 0))

            sub_parts = _chunk_text(seg_text, limit=_TTS_CHAR_LIMIT)
            for sub_text in sub_parts:
                _log.info("Synthesizing chunk of size %d", len(sub_text))
                chunk_bytes = await synthesize_v3(
                    text=sub_text,
                    voice=seg_voice,
                    role=seg_role,
                    speed=seg_speed,
                    pitch_shift=seg_pitch,
                )
                if not chunk_bytes:
                    raise RuntimeError("SpeechKit вернул пустой аудиоблок")
                audio_parts.append(chunk_bytes)
                appended_any = True

        out_bytes = _concat_mp3_parts(audio_parts)

        if not appended_any or len(out_bytes) == 0:
            raise RuntimeError("Синтез не дал аудио — все чанки были отклонены API")

        fname = f"{cache_key}.mp3"
        fpath = AUDIO_DIR / fname
        with open(fpath, "wb") as fh:
            fh.write(out_bytes)

        try:
            first = segments[0] if segments else {}
            used_voice = voice or first.get("voice", "lera")
            save_record(
                text_preview=(text[:200] + "...") if len(text) > 200 else text,
                voice=used_voice,
                role=role or first.get("role", "neutral"),
                file_path=str(fpath),
            )
            log_operation(
                "синтез",
                "успех",
                details=f"голос={used_voice}, символов={len(text)}, сегментов={len(segments)}",
            )
        except Exception as exc:
            _log.error("Ошибка сохранения записи: %s", exc)

        if request.headers.get("hx-request") == "true":
            audio_url = f"/static/audio/{fname}"
            first_seg = segments[0] if segments else {}
            display_voice = voice or first_seg.get("voice", "auto")
            display_role = role or first_seg.get("role", "")
            display_speed = first_seg.get("speed", speed)
            auto_tuned = not role
            fragment = _result_fragment(
                text,
                audio_url,
                text,
                voice=display_voice,
                role=display_role,
                speed=display_speed,
                auto_tuned=auto_tuned,
            )
            return HTMLResponse(content=fragment)
        return Response(content=out_bytes, media_type="audio/mpeg")

    except Exception as e:
        if isinstance(e, ValueError):
            return HTMLResponse(
                content=f"<div style='color:red; border:1px solid red; padding:10px;'>{escape(str(e))}</div>",
                status_code=400,
            )
        _log.error("Ошибка конвейера синтеза: %s", e)
        try:
            log_operation("синтез", "ошибка", error_msg=str(e)[:500])
        except Exception:
            pass
        return HTMLResponse(
            content=f"<div class='rounded-xl border border-red-900/60 bg-red-950/30 p-4 text-sm text-red-300'>Ошибка: {escape(str(e))}</div>",
            status_code=500,
        )


@app.post("/upload_audio")
async def upload_audio(
    request: Request,
    file: UploadFile = File(...),
    text: str = Form(""),
    source: str = Form("playground"),
):
    """Загрузить готовый MP3 файл и добавить в библиотеку."""
    try:
        text = (text or "").strip()
        source = (source or "playground").strip()

        if not text:
            raise ValueError("Пожалуйста, введите текст из файла.")

        if not file.filename or not file.filename.lower().endswith(".mp3"):
            raise ValueError("Загружайте только MP3 файлы.")

        # Сохранить файл
        audio_data = await file.read()

        if len(audio_data) > 50 * 1024 * 1024:  # 50 MB limit
            raise ValueError("Файл слишком большой (максимум 50 МБ).")

        # Генерируем имя файла
        file_hash = hashlib.md5(audio_data[:1000]).hexdigest()[:12]
        fname = f"uploaded_{file_hash}_{int(time.time())}.mp3"
        fpath = AUDIO_DIR / fname

        # Сохраняем файл
        fpath.write_bytes(audio_data)
        _log.info("Загруженный файл сохранён: %s (%d байт)", fname, len(audio_data))

        # Сохраняем запись в БД
        save_record(
            text_preview=(text[:200] + "...") if len(text) > 200 else text,
            voice="uploaded",  # Маркер что это загруженный файл
            role=source,  # Источник в поле роли
            file_path=str(fpath),
        )

        log_operation(
            "загрузка",
            "успех",
            details=f"источник={source}, файл={fname}, размер={len(audio_data)}, символов={len(text)}",
        )

        # Возвращаем результат в фрагменте
        if request.headers.get("hx-request") == "true":
            audio_url = f"/static/audio/{fname}"
            fragment = _result_fragment(
                text,
                audio_url,
                text,
                voice="uploaded",
                role=source,
            )
            return HTMLResponse(content=fragment)

        return HTMLResponse(
            content=f"<div class='rounded-xl border border-green-800/40 bg-green-950/20 p-4 text-sm text-green-200'>✓ Файл загружен! Размер: {len(audio_data) // 1024} КБ</div>",
            status_code=200,
        )

    except ValueError as e:
        return HTMLResponse(
            content=f"<div class='rounded-xl border border-yellow-800/40 bg-yellow-950/20 p-4 text-sm text-yellow-200'>⚠️ {escape(str(e))}</div>",
            status_code=400,
        )
    except Exception as e:
        _log.error("Ошибка загрузки файла: %s", e)
        try:
            log_operation("загрузка", "ошибка", error_msg=str(e)[:500])
        except Exception:
            pass
        return HTMLResponse(
            content=f"<div class='rounded-xl border border-red-900/60 bg-red-950/30 p-4 text-sm text-red-300'>Ошибка: {escape(str(e))}</div>",
            status_code=500,
        )

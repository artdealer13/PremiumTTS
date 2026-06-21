#!/usr/bin/env python3
"""
Проверка Yandex SpeechKit TTS v3 из терминала.

Примеры:
  ./.venv/bin/python scripts/test_speechkit_v3.py
  ./.venv/bin/python scripts/test_speechkit_v3.py --text "Привет" --voice lera --format WAV -o speech.wav
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import settings
from app.yandex_client import (
    TTS_URL,
    _auth_headers,
    _build_speechkit_payload,
    _speechkit_http_error,
    collect_audio_from_ndjson,
    synthesize_v3,
    validate_config,
)


def _default_output(fmt: str) -> str:
    ext = {"MP3": "mp3", "WAV": "wav", "OGG_OPUS": "ogg"}.get(fmt.upper(), "bin")
    return f"speech.{ext}"


async def _run_probe_only() -> int:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(TTS_URL)
    if resp.status_code == 405:
        print("OK: сеть до SpeechKit работает (GET -> 405 Method Not Allowed — это нормально)")
        return 0
    print(f"WARN: GET вернул {resp.status_code}, ожидали 405")
    return 1


async def _run_synthesis(args: argparse.Namespace) -> int:
    validate_config()
    fmt = args.format.upper()
    output = Path(args.output or _default_output(fmt))

    print(f"POST {TTS_URL}")
    print(f"voice={args.voice} role={args.role} format={fmt}")

    audio = await synthesize_v3(
        text=args.text,
        voice=args.voice,
        role=args.role,
        speed=args.speed,
        pitch_shift=0,
        container=fmt,
    )
    output.write_bytes(audio)
    print(f"OK: сохранено {len(audio)} байт -> {output.resolve()}")
    return 0


async def _run_raw_post(args: argparse.Namespace) -> int:
    """Синхронный POST как в curl — полезно для отладки без async-обёртки."""
    validate_config()
    fmt = args.format.upper()
    payload = _build_speechkit_payload(args.text, args.voice, args.role, args.speed, 0, container=fmt)
    headers = _auth_headers()
    headers["Content-Type"] = "application/json"

    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
        resp = await client.post(TTS_URL, headers=headers, json=payload)

    if resp.status_code != 200:
        print(_speechkit_http_error(resp.status_code, resp.text), file=sys.stderr)
        return 1

    audio = collect_audio_from_ndjson(resp.text)
    if not audio:
        print("ERROR: пустой аудиопоток — проверьте JSON и права API-ключа", file=sys.stderr)
        return 1

    output = Path(args.output or _default_output(fmt))
    output.write_bytes(audio)
    print(f"OK (raw POST): {len(audio)} байт -> {output.resolve()}")
    return 0


def _print_curl_hint(args: argparse.Namespace) -> None:
    payload = _build_speechkit_payload(args.text, args.voice, args.role, args.speed, 0, container=args.format.upper())
    payload_json = json.dumps(payload, ensure_ascii=False)
    print("\nЭквивалент curl:\n")
    print(
        "curl -sS --http1.1 -X POST \\\n"
        f"  -H 'Authorization: Api-Key $YANDEX_API_KEY' \\\n"
        f"  -H 'x-folder-id: $YANDEX_FOLDER_ID' \\\n"
        "  -H 'Content-Type: application/json' \\\n"
        f"  -d '{payload_json}' \\\n"
        f"  '{TTS_URL}' \\\n"
        "| while IFS= read -r line; do\n"
        "    echo \"$line\" | python3 -c \"import sys,json,base64; "
        "d=json.loads(sys.stdin.read()); "
        "c=d.get('result',{}).get('audioChunk',{}).get('data'); "
        "sys.stdout.buffer.write(base64.b64decode(c)) if c else None\"\n"
        f"  done > {args.output or _default_output(args.format)}"
    )


async def main() -> int:
    parser = argparse.ArgumentParser(description="Тест Yandex SpeechKit TTS v3")
    parser.add_argument("--text", default="Привет, это тест синтеза речи.")
    parser.add_argument("--voice", default="lera")
    parser.add_argument("--role", default="neutral")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--format", choices=["MP3", "WAV", "OGG_OPUS"], default="MP3")
    parser.add_argument("-o", "--output", default="")
    parser.add_argument("--probe", action="store_true", help="Только проверить сеть (GET -> 405)")
    parser.add_argument("--raw", action="store_true", help="POST без streaming-обёртки")
    parser.add_argument("--show-curl", action="store_true", help="Показать эквивалент curl")
    args = parser.parse_args()

    if args.show_curl:
        _print_curl_hint(args)
        return 0

    if args.probe:
        return await _run_probe_only()

    try:
        if args.raw:
            return await _run_raw_post(args)
        return await _run_synthesis(args)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("Заполните YANDEX_API_KEY и YANDEX_FOLDER_ID в .env", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

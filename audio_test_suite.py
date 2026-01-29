#!/usr/bin/env python3
"""
Ready-to-run REAL audio test suite for the running FastAPI app.

It will:
- send several synthesis requests (RU-only, EN-only, Mixed RU+EN)
- save resulting audio files into audio_files/
- generate backlog_report.md with timings and segment counts

Run (Terminal.app, with app already running on 127.0.0.1:8084):

    cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS
    source .venv/bin/activate  # or venv/../venv
    python audio_test_suite.py
"""

from __future__ import annotations

import time
import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import httpx

from app.language_detector import LanguageDetector


@dataclass(frozen=True)
class Case:
    name: str
    text: str
    language: str  # "ru-RU" | "en-US" | "mixed"
    voice_ru: str = "oksana"
    voice_en: str = "john"   # safe EN
    format: str = "mp3"
    sample_rate: str = "48000"


def _count_segments(det: LanguageDetector, text: str) -> tuple[int, int, int]:
    segs = det.detect_segments(text)
    total = len(segs)
    ru = sum(1 for s in segs if s.get("language") == "ru-RU")
    en = sum(1 for s in segs if s.get("language") == "en-US")
    return total, ru, en


def main() -> None:
    base_url = "http://127.0.0.1:8084"
    synth_url = f"{base_url}/synthesize_premium"

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = Path(__file__).parent / "audio_files"
    out_dir.mkdir(exist_ok=True)
    report_path = Path(__file__).parent / f"backlog_report_{stamp}.md"

    det = LanguageDetector()

    cases: list[Case] = [
        Case(
            name="ru_short",
            language="ru-RU",
            text="Привет! Сегодня мы тестируем приложение. Это короткий русский тест.",
        ),
        Case(
            name="en_short",
            language="en-US",
            text="Hello! Today we are testing the app. This is a short English test.",
            voice_en="john",
        ),
        Case(
            name="mixed_short",
            language="mixed",
            text="Привет! My name is John. Я изучаю English language. Nice to meet you!",
            voice_ru="oksana",
            voice_en="john",
        ),
        Case(
            name="mixed_longer",
            language="mixed",
            text=(
                "Привет! My name is John. Я изучаю английский язык и читаю Chandler'а. "
                "Today we are going to analyze this scene in detail. "
                "Сначала Марлоу входит в гараж, потом появляются бандиты. "
                "They start talking, and the tension grows with every line."
            ),
            voice_ru="oksana",
            voice_en="john",
        ),
    ]

    lines: list[str] = []
    lines.append(f"# Backlog report ({stamp})")
    lines.append("")
    lines.append("## Environment")
    lines.append(f"- Base URL: `{base_url}`")
    lines.append(f"- Output dir: `{out_dir}`")
    lines.append("")
    lines.append("## Results")
    lines.append("")
    lines.append("| Case | HTTP | Time (s) | Bytes | Segments (total/ru/en) | Voices (ru/en) | Saved file |")
    lines.append("|------|------|----------|-------|------------------------|----------------|------------|")

    with httpx.Client(timeout=90.0) as client:
        for c in cases:
            seg_total, seg_ru, seg_en = _count_segments(det, c.text) if c.language == "mixed" else (1, 1 if c.language == "ru-RU" else 0, 1 if c.language == "en-US" else 0)

            data = {
                "text": c.text,
                "voice": c.voice_ru,          # base voice field
                "voiceRu": c.voice_ru,
                "voiceEn": c.voice_en,
                "format": c.format,
                "sampleRate": c.sample_rate,
                "language": c.language,
                "primaryLanguage": "ru-RU",
                "outputType": "combined",
                "fileName": "",
            }

            t0 = time.perf_counter()
            resp = client.post(synth_url, data=data)
            dt_s = time.perf_counter() - t0

            saved = "-"
            size = 0
            if resp.status_code == 200:
                size = len(resp.content)
                out_path = out_dir / f"{stamp}_{c.name}_{c.language}.mp3"
                out_path.write_bytes(resp.content)
                saved = out_path.name
            else:
                # include short error in report
                try:
                    err = resp.json()
                except Exception:
                    err = {"detail": resp.text[:200]}
                lines.append(f"| {c.name} | {resp.status_code} | {dt_s:.2f} | - | {seg_total}/{seg_ru}/{seg_en} | {c.voice_ru}/{c.voice_en} | ERROR: {str(err)[:60]} |")
                continue

            lines.append(
                f"| {c.name} | {resp.status_code} | {dt_s:.2f} | {size} | {seg_total}/{seg_ru}/{seg_en} | {c.voice_ru}/{c.voice_en} | {saved} |"
            )

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved audio files to: {out_dir}")
    print(f"Generated report: {report_path}")
    print("Play the MP3 files and compare RU/EN clarity & transitions.")


if __name__ == "__main__":
    main()


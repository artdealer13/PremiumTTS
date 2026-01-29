#!/usr/bin/env python3
"""
Quick real-audio test for mixed RU/EN using the running FastAPI app.

Usage (in Terminal.app, with app already running on 127.0.0.1:8084):

    cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS
    source .venv/bin/activate  # or venv/../venv
    python mixed_audio_test.py

This will:
- Send POST /synthesize_premium with mixed Russian+English text
- Use RU voice 'oksana' and EN voice 'amira'
- Save the result as audio_files/test_mixed_YYYYMMDD_HHMMSS.mp3
"""

import datetime
from pathlib import Path

import httpx


def main() -> None:
    base_url = "http://127.0.0.1:8084"
    url = f"{base_url}/synthesize_premium"

    text = (
        "Привет! My name is John. Я изучаю английский язык и читаю Chandler'а. "
        "Today we are going to analyze this scene in detail. "
        "Сначала Марлоу входит в гараж, потом появляются бандиты. "
        "They start talking, and the tension grows with every line."
    )

    data = {
        "text": text,
        "voice": "oksana",
        "voiceRu": "oksana",
        "voiceEn": "john",
        "format": "mp3",
        "sampleRate": "48000",
        "language": "mixed",
        "primaryLanguage": "ru-RU",
        "outputType": "combined",
        "fileName": "",
    }

    print("Sending mixed RU/EN synthesis request...")
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(url, data=data)

    print(f"HTTP {resp.status_code}")
    if resp.status_code != 200:
        try:
            print("Error detail:", resp.json())
        except Exception:
            print("Body:", resp.text[:500])
        return

    audio_dir = Path(__file__).parent / "audio_files"
    audio_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = audio_dir / f"test_mixed_{ts}.mp3"
    out_path.write_bytes(resp.content)

    size_kb = len(resp.content) / 1024
    print(f"Saved: {out_path} (~{size_kb:.1f} KB)")
    print("Open it in any player to judge real mixed RU/EN quality and performance.")


if __name__ == "__main__":
    main()


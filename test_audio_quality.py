#!/usr/bin/env python3
"""
Диагностика качества синтеза.
Сравниваем:
1. Прямой MP3 от Yandex (без обработки)
2. Через наше приложение
"""

import sys
import os
from pathlib import Path

# Добавляем проект в path
sys.path.insert(0, str(Path(__file__).parent))

from app.yandex_client import synthesize_v3
from app.config import settings
import time

test_text = "Привет! Как дела? Все ли понимаешь?"

if not settings.yandex_api_key or not settings.yandex_folder_id:
    print("❌ ОШИБКА: YANDEX_API_KEY или YANDEX_FOLDER_ID не заданы в .env")
    sys.exit(1)

print("=" * 60)
print("ТЕСТ КАЧЕСТВА ЗВУКА")
print("=" * 60)
print(f"\nТекст: {test_text}")
print(f"API ключ: {'✓ задан' if settings.yandex_api_key else '✗ не задан'}")
print(f"Folder ID: {'✓ задан' if settings.yandex_folder_id else '✗ не задан'}")

print("\n" + "=" * 60)
print("ТЕСТ 1: Прямой синтез (без обработки)")
print("=" * 60)

try:
    # Синтезируем с разными голосами
    voices = ["lera", "dasha", "alexander"]
    roles = ["neutral", "friendly", "good"]

    for voice in voices:
        for role in roles:
            try:
                print(f"\n🎙️ Синтез: голос={voice}, стиль={role}")

                start_time = time.time()
                audio_data = synthesize_v3(
                    text=test_text,
                    voice=voice,
                    role=role,
                    speed=1.0,
                    pitch_shift=0,
                )
                elapsed = time.time() - start_time

                if audio_data:
                    size_kb = len(audio_data) / 1024
                    print(f"   ✓ Успешно: {size_kb:.1f} KB за {elapsed:.2f}s")

                    # Сохраняем для проверки
                    output_file = Path(f"/tmp/test_{voice}_{role}.mp3")
                    output_file.write_bytes(audio_data)
                    print(f"   → Сохранено: {output_file}")
                else:
                    print(f"   ✗ Ошибка: пустой результат")

            except Exception as e:
                print(f"   ✗ Ошибка: {e}")

    print("\n" + "=" * 60)
    print("СОХРАНЁННЫЕ ФАЙЛЫ для проверки:")
    print("=" * 60)
    print("\nЭти MP3 файлы можно открыть и прослушать:")
    for f in Path("/tmp").glob("test_*.mp3"):
        size_kb = f.stat().st_size / 1024
        print(f"  {f.name} ({size_kb:.1f} KB)")

    print("\n💡 ПОДСКАЗКА: Если звук плохой здесь, то проблема в Yandex API.")
    print("💡 Если звук хороший здесь, но плохой в приложении - проблема в обработке.")

except Exception as e:
    print(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

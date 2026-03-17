#!/usr/bin/env python3
"""
Простой тестовый синтез речи для проверки работы Yandex SpeechKit
"""

import asyncio
import sys
from pathlib import Path

import pytest

# Добавляем путь к модулям приложения
sys.path.insert(0, str(Path(__file__).parent))

from app.config import Config
from app.yandex_client import YandexClient
from app.audio_processor import AudioProcessor
from app.voice_manager import VoiceManager
from app.language_detector import LanguageDetector
from app.synthesis import SynthesisPipeline


@pytest.mark.asyncio
async def test_synthesis():
    """Тестовый синтез простой фразы"""
    print("🎤 Тестовый синтез речи Yandex SpeechKit")
    print("-" * 50)

    base_dir = Path(__file__).parent
    config = Config(base_dir)

    # Проверка конфигурации
    import os

    api_key = os.environ.get("YANDEX_API_KEY", "").strip()
    if not config.service_account and not api_key:
        print("❌ Не найден service_account_key.json и не задан YANDEX_API_KEY")
        print("   См. YANDEX_SETUP.md для настройки")
        return False

    folder_id = (config.service_account or {}).get("folder_id", "") or os.environ.get(
        "YANDEX_FOLDER_ID", ""
    )
    if not folder_id or folder_id == "УКАЖИТЕ_YANDEX_FOLDER_ID":
        print("❌ folder_id не задан")
        print("   export YANDEX_FOLDER_ID=ваш_folder_id")
        return False

    auth_mode = "API Key" if api_key else "IAM (service account)"
    print(f"✓ Режим аутентификации: {auth_mode}")
    print(f"✓ Folder ID: {folder_id}")
    print()

    # Инициализация компонентов
    yandex_client = YandexClient(config.service_account or {"folder_id": folder_id})
    audio_processor = AudioProcessor()
    voice_manager = VoiceManager()
    language_detector = LanguageDetector()

    pipeline = SynthesisPipeline(
        yandex_client=yandex_client,
        audio_processor=audio_processor,
        voice_manager=voice_manager,
        language_detector=language_detector,
        audio_dir=config.audio_dir,
        folder_id=folder_id,
    )

    # Тестовый текст
    test_text = "Привет! Это тестовый синтез речи."
    test_voice = "alena"
    test_format = "mp3"

    print(f"📝 Текст: {test_text}")
    print(f"🎵 Голос: {test_voice}")
    print(f"📦 Формат: {test_format}")
    print()
    print("⏳ Синтез...")

    try:
        output_path, filename = await pipeline.run(
            text=test_text,
            voice=test_voice,
            voice_ru=test_voice,
            voice_en=test_voice,
            format=test_format,
            sample_rate="48000",
            language="ru-RU",
        )

        file_size = output_path.stat().st_size
        print()
        print("✅ УСПЕХ! Синтез завершен")
        print(f"   Файл: {filename}")
        print(f"   Путь: {output_path}")
        print(f"   Размер: {file_size / 1024:.1f} KB")
        print()
        print(f"Воспроизвести: afplay {output_path}")

        await yandex_client.close()
        return True

    except Exception as e:
        print()
        print(f"❌ ОШИБКА: {type(e).__name__}")

        # Показываем сообщение пользователя если есть
        if hasattr(e, "user_message"):
            print(f"   {e.user_message}")
        elif str(e):
            print(f"   {e}")
        print()

        # Показываем полный traceback для детальной диагностики
        import traceback

        print("Детали ошибки:")
        traceback.print_exc()
        print()

        if (
            "401" in str(e)
            or "Unauthorized" in str(e)
            or "PermissionDenied" in str(e)
            or type(e).__name__ == "YandexAuthError"
        ):
            print("🔍 Это ошибка прав доступа к Yandex SpeechKit!")
            print()
            print("📋 Необходимые действия:")
            print("   1. Запустите диагностику: python diagnose_yandex_401.py")
            print("   2. Следуйте инструкциям в YANDEX_SETUP.md")
            print("   3. Или выполните: ./fix_yandex_permissions.sh")
            print()
            print("💡 Краткая инструкция:")
            print("   - Откройте https://console.cloud.yandex.ru/")
            print("   - Каталог: b1g3uec2d4jedr6ik9lp")
            print("   - Управление доступом → Сервисный аккаунт: ajefp15v5oqpjtoit669")
            print("   - Назначить роль: 'Пользователь SpeechKit'")
            print("   - Подождать 2-3 минуты")

        await yandex_client.close()
        return False


if __name__ == "__main__":
    success = asyncio.run(test_synthesis())
    sys.exit(0 if success else 1)

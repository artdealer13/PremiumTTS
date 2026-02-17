#!/usr/bin/env python3
"""
Диагностика 401 Unauthorized при работе с Yandex SpeechKit.
Запуск: python diagnose_yandex_401.py

Показывает, на каком этапе возникает 401: IAM токен или TTS API.
"""
import json
import sys
from pathlib import Path

# Добавляем корень проекта в путь
sys.path.insert(0, str(Path(__file__).parent))

def main():
    base = Path(__file__).parent
    key_paths = [
        base / "service_account_key.json",
        base.parent / "service_account_key.json",
    ]
    import os
    api_key = os.environ.get("YANDEX_API_KEY", "").strip()
    key_path = next((p for p in key_paths if p.exists()), None)
    if not key_path and not api_key:
        print("❌ service_account_key.json не найден и YANDEX_API_KEY не задан.")
        print("   Положите файл в папку PremiumTTS или: export YANDEX_API_KEY=...")
        return 1
    if api_key:
        print("✓ YANDEX_API_KEY задан (альтернатива IAM)")
        print(f"  folder_id: {os.environ.get('YANDEX_FOLDER_ID', '(не задан)')}")
        account = {"folder_id": os.environ.get("YANDEX_FOLDER_ID", "").strip() or "УКАЖИТЕ_YANDEX_FOLDER_ID"}
        folder_id = account["folder_id"]
        if folder_id == "УКАЖИТЕ_YANDEX_FOLDER_ID":
            print("❌ export YANDEX_FOLDER_ID=ваш_folder_id")
            return 1
    else:
        print(f"✓ Ключ найден: {key_path.absolute()}")
        with open(key_path, "r", encoding="utf-8") as f:
            account = json.load(f)

    if not api_key:
        sa_id = account.get("service_account_id", "")
        key_id = account.get("id", "")
        print(f"  service_account_id: {sa_id}")
        print(f"  key id: {key_id}")

        required = ["id", "service_account_id", "private_key", "folder_id"]
        missing = [k for k in required if not account.get(k)]
        if missing:
            print(f"❌ В JSON отсутствуют поля: {missing}")
            if "folder_id" in missing:
                print("   Добавьте folder_id или: export YANDEX_FOLDER_ID=...")
            return 1
        print(f"✓ Поля: id, service_account_id, private_key, folder_id — есть")

        pk = account.get("private_key", "")
        if pk and ("\\n" in pk or "\\r" in pk):
            pk = pk.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
            account["private_key"] = pk
            print("✓ private_key: исправлены literal \\n/\\r → переносы строк")

        folder_id = account.get("folder_id", "")
        print(f"  folder_id: {folder_id}")

    # Шаг 1: IAM токен (пропуск при API key)
    print("\n--- Шаг 1: Запрос IAM токена ---")
    if api_key:
        token = ""
        print("✓ Пропуск (используется YANDEX_API_KEY)")
    else:
        try:
            import asyncio
            from app.yandex_client import YandexClient

            async def _get_token():
                client = YandexClient(account)
                try:
                    return await client.get_iam_token()
                finally:
                    await client.close()

            token = asyncio.run(_get_token())
            if token and len(token) > 10:
                print(f"✓ IAM токен получен: {token[:15]}...")
            else:
                print("❌ IAM токен пустой или короткий")
                return 1
        except Exception as e:
            err = str(e)
            print(f"❌ Ошибка при получении IAM токена:\n   {err}")
            if "401" in err or "401" in repr(e):
                print("\n   → 401 на этапе IAM: неверный ключ или формат.")
                print("   → Проверьте: YANDEX_SETUP.md, раздел «Если 401 при получении IAM-токена»")
                print("   → Пересоздайте ключ в консоли Yandex Cloud.")
            return 1

    # Шаг 2: TTS API
    print("\n--- Шаг 2: Запрос к TTS API (тест «Привет») ---")
    try:
        import asyncio
        from app.yandex_client import YandexClient

        async def _synthesize(use_bearer=True):
            os.environ["YANDEX_API_KEY_HEADER"] = "Bearer" if use_bearer else "Api-Key"
            client = YandexClient(account)
            try:
                return await client.synthesize(
                    text="Привет",
                    voice="alena",
                    language="ru-RU",
                    format="mp3",
                    sample_rate="48000",
                    folder_id=folder_id,
                    iam_token=token,
                )
            finally:
                await client.close()

        audio = None
        try:
            audio = asyncio.run(_synthesize(use_bearer=True))  # Bearer по умолчанию
        except Exception as e1:
            if api_key and "401" in str(e1):
                print("   Bearer дал 401, пробуем Api-Key...")
                try:
                    os.environ["YANDEX_API_KEY_HEADER"] = "Api-Key"
                    audio = asyncio.run(_synthesize(use_bearer=False))
                    if audio:
                        print("   ✓ Api-Key сработал! Добавьте в yandex_api_env.sh: export YANDEX_API_KEY_HEADER=Api-Key")
                except Exception:
                    pass
            if audio is None:
                raise e1
        if audio and len(audio) > 100:
            print(f"✓ TTS API: аудио получено ({len(audio)} байт)")
        else:
            print("⚠ TTS API: ответ пустой или слишком короткий")
    except Exception as e:
        err = str(e)
        print(f"❌ Ошибка при TTS синтезе:\n   {err}")
        if "401" in err or "unauthorized" in err.lower():
            if api_key:
                print("\n   → 401 при API-ключе: проверьте:")
                print("   → API-ключ создан в Yandex Cloud (Управление доступом → API-ключи)")
                print("   → Сервисный аккаунт/пользователь ключа имеет роль «Пользователь SpeechKit» в каталоге")
                print("   → YANDEX_FOLDER_ID совпадает с каталогом, где выдана роль")
            else:
                print("\n   → 401 на этапе TTS: нет прав SpeechKit в каталоге.")
                print("   → Убедитесь, что ключ новый (service_account_id выше) — не старый из кэша.")
                print("   → Остановите приложение (Ctrl+C), если запущено — оно держит старый ключ в памяти.")
                print("   → Выдайте сервисному аккаунту роль «Пользователь SpeechKit» в каталоге.")
                print("   → Кэш IAM: подождите 3 минуты после назначения роли/пересоздания ключа.")
            print("   → См. YANDEX_SETUP.md")
        return 1

    print("\n✓ Диагностика пройдена. Синтез должен работать.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

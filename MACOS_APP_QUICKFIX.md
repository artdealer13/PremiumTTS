# 🔧 Быстрое решение проблем с macOS приложением

## Иконка запускает старую версию?

```bash
cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS
./scripts/refresh_macos_app.sh
```

Этот скрипт:
- ✅ Пересоздаст .app bundle
- ✅ Очистит кэш macOS
- ✅ Перезапустит Dock
- ✅ Обновит все метаданные

## После выполнения:

1. Подождите 2-3 секунды пока Dock перезапустится
2. Запустите приложение через иконку в Applications
3. Если не помогло — перезагрузите macOS

## Подробная документация:

См. [README_MACOS_APP.md](README_MACOS_APP.md)

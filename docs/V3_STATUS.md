# Yandex TTS v3 Status (актуально на 2026-04-05)

## Коротко
В проекте сейчас используется гибридный режим синтеза:
- v3 для role-capable голосов;
- v1 для остальных (например, legacy и EN `john`).

Это уже не «v1-only» режим для API key: авторизация v3 работает и через `Api-Key`, и через IAM.

## Проверено в коде
- [app/yandex_client.py](app/yandex_client.py)
  - `_should_use_v3(...)`: включает v3 для голосов из `_VOICE_ROLE_CAPABILITIES`.
  - `_synthesize_v3(...)`: строит `Authorization` как `Api-Key ...` или `Bearer ...`.
  - retry без role при `400` и неподдерживаемой роли.
- [app/voice_manager.py](app/voice_manager.py)
  - RU default: `alena`.
  - В `VOICE_MAP` добавлены premium голоса (`marina`, `dasha`, `kirill`, `alexander`, `masha`, `lera`).
- [app/settings.py](app/settings.py)
  - `default_format = "oggopus"`.

## Что это значит для качества
- RU качество улучшено за счет корректного default-голоса и доступности premium v3 голосов.
- EN остается ограниченным голосом `john` (платформенное ограничение Yandex v1).
- Mixed режим стабилен: RU сегменты могут идти по v3, EN сегменты по v1.

## Что показывать на защите
1. Кейс RU с `alena`/`kirill`, где срабатывает v3-путь.
2. Кейс EN `john`, где используется v1.
3. Объяснение гибридного подхода как осознанного trade-off для стабильности и качества.

## Next Sprint (практично)
1. Добавить в UI явный индикатор версии синтеза в карточке результата (`v1`/`v3`) для прозрачности демо.
2. Зафиксировать короткий baseline на 3 текстах (RU / EN / mixed) и сохранить в docs.
3. По результатам baseline принять финальное Go/No-Go по дополнительному EN провайдеру.

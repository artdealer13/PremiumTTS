# Yandex SpeechKit TTS v3 — рабочий запрос

## Диагностика: что уже хорошо

Если `curl -v https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis` возвращает:

```text
HTTP/1.1 405 Method Not Allowed
Method Not Allowed
```

это **нормально**: DNS, TLS и сеть работают. Эндпоинт принимает только **POST**.

## Минимальный JSON

Обязательные поля:

| Поле | Описание |
|------|----------|
| `text` | Текст для озвучки (до ~250 символов на один запрос) |
| `outputAudioSpec.containerAudio.containerAudioType` | `WAV`, `MP3` или `OGG_OPUS` |
| `hints` | Массив подсказок: `voice`, `role`, `speed`, `pitchShift` |

Заголовки:

| Заголовок | Значение |
|-----------|----------|
| `Authorization` | `Api-Key <YANDEX_API_KEY>` **или** `Bearer <IAM_TOKEN>` |
| `x-folder-id` | ID каталога Yandex Cloud |
| `Content-Type` | `application/json` |

## Api-Key vs IAM Bearer

| Способ | Когда использовать |
|--------|-------------------|
| `Api-Key` | Проще для курсовой: ключ сервисного аккаунта в `.env` |
| `Bearer` | IAM-токен с ограниченным сроком жизни (~12 ч), нужен refresh |

Для обоих способов сервисному аккаунту нужна роль **`ai.speechkit.tts.user`** в каталоге.

## curl → WAV

```bash
./scripts/speechkit_curl_example.sh "Привет" lera WAV speech.wav
```

Или вручную:

```bash
source .env

curl -sS --http1.1 -X POST \
  -H "Authorization: Api-Key $YANDEX_API_KEY" \
  -H "x-folder-id: $YANDEX_FOLDER_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Привет, это тест.",
    "outputAudioSpec": {"containerAudio": {"containerAudioType": "WAV"}},
    "hints": [{"voice": "lera"}, {"role": "neutral"}, {"speed": 1.0}],
    "loudnessNormalizationType": "LUFS"
  }' \
  https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis \
| while IFS= read -r line; do
    echo "$line" | jq -r '.result.audioChunk.data // empty' | base64 -d
  done > speech.wav
```

Ответ — **NDJSON**: каждая строка — JSON с `result.audioChunk.data` (base64).

## Python (httpx)

```bash
./.venv/bin/python scripts/test_speechkit_v3.py --text "Привет" --voice lera --format WAV -o speech.wav
```

Проверка только сети:

```bash
./.venv/bin/python scripts/test_speechkit_v3.py --probe
```

## Частые ошибки

| Симптом | Причина | Решение |
|---------|---------|---------|
| `405 Method Not Allowed` на GET | Неверный метод | Используйте POST |
| `ConnectTimeout` | Сеть/VPN/фаервол | Проверьте доступ к `tts.api.cloud.yandex.net:443` |
| `401` | Неверный ключ/токен | Проверьте `YANDEX_API_KEY` |
| `403` | Нет прав | Выдайте роль `ai.speechkit.tts.user` |
| `400` | Неверный JSON | Проверьте `containerAudioType`, голос, роль |
| Пустой файл | Не разобран NDJSON | Декодируйте каждую строку ответа |

## Голоса в этом проекте

В пользовательском интерфейсе используются только `lera` и `alexander`.

Это осознанное ограничение: слабые или роботизированные голоса не показываются пользователю. `philip` убран, потому что в текущем Yandex Cloud каталоге возвращает `403 Feature permission denied`.

Голос `marina` — из старого API v1, в v3 может не работать.

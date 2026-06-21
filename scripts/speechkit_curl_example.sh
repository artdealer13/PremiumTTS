#!/usr/bin/env bash
# Пример рабочего POST к Yandex SpeechKit TTS v3.
# Требует: .env с YANDEX_API_KEY и YANDEX_FOLDER_ID, jq (опционально), python3.

set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

: "${YANDEX_API_KEY:?Задайте YANDEX_API_KEY в .env}"
: "${YANDEX_FOLDER_ID:?Задайте YANDEX_FOLDER_ID в .env}"

TEXT="${1:-Привет, это тест синтеза.}"
VOICE="${2:-lera}"
FORMAT="${3:-WAV}"
OUT="${4:-speech.wav}"

PAYLOAD=$(cat <<EOF
{
  "text": "$TEXT",
  "outputAudioSpec": {
    "containerAudio": {
      "containerAudioType": "$FORMAT"
    }
  },
  "hints": [
    {"voice": "$VOICE"},
    {"role": "neutral"},
    {"speed": 1.0}
  ],
  "loudnessNormalizationType": "LUFS"
}
EOF
)

echo "POST https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"
echo "voice=$VOICE format=$FORMAT -> $OUT"

curl -sS --http1.1 -X POST \
  -H "Authorization: Api-Key ${YANDEX_API_KEY}" \
  -H "x-folder-id: ${YANDEX_FOLDER_ID}" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" \
  "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis" \
| while IFS= read -r line; do
    if command -v jq >/dev/null 2>&1; then
      chunk=$(printf '%s' "$line" | jq -r '.result.audioChunk.data // empty')
      [[ -n "$chunk" ]] && printf '%s' "$chunk" | base64 -d
    else
      printf '%s' "$line" | python3 -c "
import sys, json, base64
line = sys.stdin.read().strip()
if not line:
    raise SystemExit
data = json.loads(line).get('result', {}).get('audioChunk', {}).get('data')
if data:
    sys.stdout.buffer.write(base64.b64decode(data))
"
    fi
  done > "$OUT"

echo "OK: $(wc -c < "$OUT") bytes -> $OUT"

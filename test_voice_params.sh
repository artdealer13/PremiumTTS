#!/bin/bash
# Test voice parameters: speed and emotion
# Usage: ./test_voice_params.sh

set -e

BASE_URL="http://127.0.0.1:8084"

echo "🎙️ Testing Voice Parameters (Speed & Emotion)"
echo "=============================================="
echo ""

# Test 1: Normal speed, neutral emotion (baseline)
echo "📌 Test 1: Normal speed (1.0x), neutral emotion"
curl -X POST "$BASE_URL/synthesize_premium" \
  -F "text=Привет! Это тест обычной скорости и нейтральной эмоции." \
  -F "voice=alena" \
  -F "language=ru-RU" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=1.0" \
  -F "emotion=neutral" \
  -o "test_speed_1.0_neutral.mp3"

if [ -f "test_speed_1.0_neutral.mp3" ]; then
  size=$(wc -c < "test_speed_1.0_neutral.mp3")
  echo "✅ Success! File size: $size bytes"
else
  echo "❌ Failed!"
  exit 1
fi
echo ""

# Test 2: Slow speed (0.7x), good emotion
echo "📌 Test 2: Slow speed (0.7x), good emotion"
curl -X POST "$BASE_URL/synthesize_premium" \
  -F "text=Медленная добрая речь для детей и обучения." \
  -F "voice=alena" \
  -F "language=ru-RU" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=0.7" \
  -F "emotion=good" \
  -o "test_speed_0.7_good.mp3"

if [ -f "test_speed_0.7_good.mp3" ]; then
  size=$(wc -c < "test_speed_0.7_good.mp3")
  echo "✅ Success! File size: $size bytes"
else
  echo "❌ Failed!"
  exit 1
fi
echo ""

# Test 3: Fast speed (1.5x), neutral emotion
echo "📌 Test 3: Fast speed (1.5x), neutral emotion"
curl -X POST "$BASE_URL/synthesize_premium" \
  -F "text=Быстрая речь для аудиокниг и продуктивного прослушивания." \
  -F "voice=filipp" \
  -F "language=ru-RU" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=1.5" \
  -F "emotion=neutral" \
  -o "test_speed_1.5_neutral.mp3"

if [ -f "test_speed_1.5_neutral.mp3" ]; then
  size=$(wc -c < "test_speed_1.5_neutral.mp3")
  echo "✅ Success! File size: $size bytes"
else
  echo "❌ Failed!"
  exit 1
fi
echo ""

# Test 4: Normal speed, evil emotion
echo "📌 Test 4: Normal speed (1.0x), evil emotion"
curl -X POST "$BASE_URL/synthesize_premium" \
  -F "text=Внимание! Критическое предупреждение! Немедленно обратите внимание!" \
  -F "voice=filipp" \
  -F "language=ru-RU" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=1.0" \
  -F "emotion=evil" \
  -o "test_speed_1.0_evil.mp3"

if [ -f "test_speed_1.0_evil.mp3" ]; then
  size=$(wc -c < "test_speed_1.0_evil.mp3")
  echo "✅ Success! File size: $size bytes"
else
  echo "❌ Failed!"
  exit 1
fi
echo ""

# Test 5: Very fast speed (2.0x), good emotion (stress test)
echo "📌 Test 5: Very fast speed (2.0x), good emotion"
curl -X POST "$BASE_URL/synthesize_premium" \
  -F "text=Очень быстрая дружелюбная речь для экстремального ускорения." \
  -F "voice=alena" \
  -F "language=ru-RU" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=2.0" \
  -F "emotion=good" \
  -o "test_speed_2.0_good.mp3"

if [ -f "test_speed_2.0_good.mp3" ]; then
  size=$(wc -c < "test_speed_2.0_good.mp3")
  echo "✅ Success! File size: $size bytes"
else
  echo "❌ Failed!"
  exit 1
fi
echo ""

# Test 6: English with speed and emotion
echo "📌 Test 6: English (1.2x speed, neutral emotion)"
curl -X POST "$BASE_URL/synthesize_premium" \
  -F "text=This is a test of English speech synthesis with custom speed parameter." \
  -F "voice=john" \
  -F "language=en-US" \
  -F "format=mp3" \
  -F "sampleRate=48000" \
  -F "speed=1.2" \
  -F "emotion=neutral" \
  -o "test_english_1.2_neutral.mp3"

if [ -f "test_english_1.2_neutral.mp3" ]; then
  size=$(wc -c < "test_english_1.2_neutral.mp3")
  echo "✅ Success! File size: $size bytes"
else
  echo "❌ Failed!"
  exit 1
fi
echo ""

# Summary
echo "=============================================="
echo "🎉 All voice parameter tests completed!"
echo ""
echo "Generated files:"
ls -lh test_*.mp3 2>/dev/null || echo "No files found"
echo ""
echo "🔊 To listen:"
echo "   macOS:  afplay test_*.mp3"
echo "   Linux:  mpg123 test_*.mp3"
echo ""
echo "🧹 To clean up:"
echo "   rm test_*.mp3"

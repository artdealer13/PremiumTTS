#!/bin/bash
# Тест иностранной речи (английский + mixed mode)

echo "🎤 Тест синтеза иностранной речи"
echo "================================"

# Проверка что приложение запущено
if ! curl -s http://127.0.0.1:8084 > /dev/null 2>&1; then
    echo "⚠️  Приложение не запущено. Запускаю..."
    nohup ./start_premium.sh > /tmp/app_start.log 2>&1 &
    sleep 8
fi

echo ""
echo "1️⃣ Тест английской речи (голос John)..."
curl -X POST http://127.0.0.1:8084/synthesize_premium \
  -F "text=Hello! This is a test of English speech synthesis using Yandex API." \
  -F "voice=john" \
  -F "language=en-US" \
  --output audio_files/test_english.mp3 \
  --silent \
  --write-out "Status: %{http_code} | Size: %{size_download} bytes\n"

echo ""
echo "2️⃣ Тест смешанного режима (Alena + John)..."
curl -X POST http://127.0.0.1:8084/synthesize_premium \
  -F "text=Привет! Меня зовут Алёна. Hello! My name is John. Это пример смешанной речи!" \
  -F "voiceRu=alena" \
  -F "voiceEn=john" \
  -F "language=mixed" \
  --output audio_files/test_mixed.mp3 \
  --silent \
  --write-out "Status: %{http_code} | Size: %{size_download} bytes\n"

echo ""
echo "3️⃣ Тест немецкого голоса (Lea)..."
curl -X POST http://127.0.0.1:8084/synthesize_premium \
  -F "text=Guten Tag! Wie geht es Ihnen?" \
  -F "voice=lea" \
  -F "language=de-DE" \
  --output audio_files/test_german.mp3 \
  --silent \
  --write-out "Status: %{http_code} | Size: %{size_download} bytes\n"

echo ""
echo "📊 Результаты:"
echo "-------------"
ls -lh audio_files/test_*.mp3 2>/dev/null | awk '{print $9, "-", $5}'

echo ""
echo "✅ Тесты завершены! Проверьте файлы в audio_files/"

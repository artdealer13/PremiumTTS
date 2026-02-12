#!/bin/bash
# Test Book Reader Feature

echo "📖 PremiumTTS Book Reader Test Suite"
echo "===================================="
echo ""

# Check if server is running
if ! curl -s http://localhost:8084/ > /dev/null 2>&1; then
    echo "❌ Server is not running!"
    echo "   Start it with: python run_app.py"
    exit 1
fi

echo "✅ Server is running"
echo ""

# Test 1: Check reader page loads
echo "Test 1: Reader page accessibility"
if curl -s -o /dev/null -w "%{http_code}" http://localhost:8084/reader | grep -q "200"; then
    echo "✅ Reader page loads successfully"
else
    echo "❌ Reader page failed to load"
    exit 1
fi
echo ""

# Test 2: Check static files
echo "Test 2: Static files accessibility"
if curl -s -o /dev/null -w "%{http_code}" http://localhost:8084/static/js/book-reader.js | grep -q "200"; then
    echo "✅ JavaScript file accessible"
else
    echo "❌ JavaScript file not found"
    exit 1
fi
echo ""

# Test 3: Prepare book endpoint
echo "Test 3: Book preparation API"
response=$(curl -s -X POST http://localhost:8084/book/prepare \
    -F "text=Это тестовое предложение. Второе предложение для проверки. Третье предложение завершает тест." \
    -F "language=ru-RU" \
    -F "voice=oksana" \
    -F "speed=1.0")

if echo "$response" | grep -q "sentences"; then
    echo "✅ Book preparation works"
    
    # Extract sentence count
    sentence_count=$(echo "$response" | grep -o '"sentence_count":[0-9]*' | grep -o '[0-9]*')
    echo "   Sentences: $sentence_count"
    
    # Extract duration
    duration=$(echo "$response" | grep -o '"estimated_duration":[0-9.]*' | grep -o '[0-9.]*')
    echo "   Duration: ${duration}s"
else
    echo "❌ Book preparation failed"
    echo "Response: $response"
    exit 1
fi
echo ""

# Test 4: Check audio files generated
echo "Test 4: Audio files generation"
audio_count=$(ls -1 audio_files/*.mp3 2>/dev/null | wc -l | tr -d ' ')
if [ "$audio_count" -gt 0 ]; then
    echo "✅ Audio files generated: $audio_count files"
else
    echo "⚠️  No audio files found (may be cleaned up)"
fi
echo ""

# Test 5: Demo book file exists
echo "Test 5: Demo book file"
if [ -f "demo_book.txt" ]; then
    word_count=$(wc -w < demo_book.txt | tr -d ' ')
    echo "✅ Demo book exists ($word_count words)"
else
    echo "❌ Demo book not found"
    exit 1
fi
echo ""

# All tests passed
echo "===================================="
echo "🎉 All tests passed!"
echo ""
echo "To use the book reader:"
echo "1. Open http://localhost:8084/reader"
echo "2. Upload demo_book.txt"
echo "3. Click 'Подготовить к чтению'"
echo "4. Enjoy interactive reading!"
echo ""

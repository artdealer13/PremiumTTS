#!/usr/bin/env python3
"""
Демонстрация новых утилит и улучшений в PremiumTTS.
Запустите: python demo_improvements.py
"""

import sys
from pathlib import Path

# Добавляем путь к модулям
sys.path.insert(0, str(Path(__file__).parent))

from app.utils import ValidationUtils, FormatUtils, PathUtils
from app.text_processor import TextProcessor
from app.language_detector import LanguageDetector


def demo_validation():
    """Демонстрация ValidationUtils"""
    print("\n" + "="*60)
    print("📝 ДЕМОНСТРАЦИЯ ValidationUtils")
    print("="*60)
    
    # Email validation
    emails = ["user@example.com", "invalid-email", "test@test.ru"]
    print("\n✉️  Email валидация:")
    for email in emails:
        is_valid = ValidationUtils.is_valid_email(email)
        status = "✅ валидный" if is_valid else "❌ невалидный"
        print(f"   {email:25} -> {status}")
    
    # Filename sanitization
    print("\n📁 Очистка имен файлов:")
    filenames = ["normal.txt", "bad<>name?.txt", "путь/к/файлу.mp3"]
    for filename in filenames:
        safe = ValidationUtils.sanitize_filename(filename)
        print(f"   {filename:25} -> {safe}")
    
    # Text length validation
    print("\n📏 Валидация длины текста:")
    texts = ["OK", "Too short", "A" * 100]
    for text in texts:
        is_valid, error = ValidationUtils.validate_text_length(
            text, min_length=5, max_length=50
        )
        if is_valid:
            print(f"   '{text[:20]}...' -> ✅ валидный")
        else:
            print(f"   '{text[:20]}...' -> ❌ {error}")


def demo_formatting():
    """Демонстрация FormatUtils"""
    print("\n" + "="*60)
    print("🎨 ДЕМОНСТРАЦИЯ FormatUtils")
    print("="*60)
    
    # File size formatting
    print("\n💾 Форматирование размера файлов:")
    sizes = [512, 1024, 1048576, 1073741824, 5 * 1024 * 1024]
    for size in sizes:
        formatted = FormatUtils.format_file_size(size)
        print(f"   {size:>15,} байт -> {formatted:>10}")
    
    # Duration formatting
    print("\n⏱️  Форматирование времени:")
    durations = [5.5, 45, 90, 3661, 7265]
    for duration in durations:
        formatted = FormatUtils.format_duration(duration)
        print(f"   {duration:>8.1f} сек -> {formatted:>10}")
    
    # Text truncation
    print("\n✂️  Обрезка текста:")
    long_text = "Это очень длинный текст, который нужно обрезать для отображения"
    for max_len in [20, 30, 100]:
        truncated = FormatUtils.truncate_text(long_text, max_length=max_len)
        print(f"   max={max_len}: {truncated}")


def demo_text_processor():
    """Демонстрация TextProcessor"""
    print("\n" + "="*60)
    print("📄 ДЕМОНСТРАЦИЯ TextProcessor")
    print("="*60)
    
    # Short text
    short_text = "Короткий текст"
    chunks = TextProcessor.split_text(short_text, max_length=100)
    print(f"\n✅ Короткий текст ({len(short_text)} символов):")
    print(f"   Количество частей: {len(chunks)}")
    
    # Long text
    paragraphs = [
        "Первый параграф с довольно длинным текстом.",
        "Второй параграф тоже содержит информацию.",
        "Третий параграф добавляет еще больше контента."
    ]
    long_text = "\n\n".join(paragraphs)
    chunks = TextProcessor.split_text(long_text, max_length=50)
    print(f"\n📚 Длинный текст ({len(long_text)} символов, max=50):")
    print(f"   Количество частей: {len(chunks)}")
    for i, chunk in enumerate(chunks, 1):
        print(f"   Часть {i}: {len(chunk)} символов")


def demo_language_detector():
    """Демонстрация LanguageDetector"""
    print("\n" + "="*60)
    print("🌐 ДЕМОНСТРАЦИЯ LanguageDetector")
    print("="*60)
    
    detector = LanguageDetector()
    
    # Test texts
    tests = [
        "Привет, как дела?",
        "Hello, how are you?",
        "Привет! This is mixed текст with English words.",
        "Я учу Python и JavaScript для создания веб-приложений."
    ]
    
    for text in tests:
        segments = detector.detect_segments(text)
        print(f"\n📝 Текст: '{text}'")
        print(f"   Сегментов: {len(segments)}")
        for i, seg in enumerate(segments, 1):
            lang_emoji = "🇷🇺" if seg['language'] == 'ru-RU' else "🇬🇧"
            print(f"   {i}. {lang_emoji} [{seg['language']}] '{seg['text'][:40]}...'")
    
    # Cache demo
    print("\n💾 Кэширование:")
    print(f"   Размер кэша: {len(detector._word_cache)} слов")
    detector.clear_cache()
    print(f"   После очистки: {len(detector._word_cache)} слов")


def demo_path_utils():
    """Демонстрация PathUtils"""
    print("\n" + "="*60)
    print("📂 ДЕМОНСТРАЦИЯ PathUtils")
    print("="*60)
    
    # Create temp directory
    temp_dir = Path("temp_demo")
    PathUtils.ensure_directory(temp_dir)
    print(f"\n✅ Создана директория: {temp_dir}")
    print(f"   Существует: {temp_dir.exists()}")
    
    # Unique filename
    unique1 = PathUtils.get_unique_filename(temp_dir, "test", ".txt")
    unique2 = PathUtils.get_unique_filename(temp_dir, "test", ".txt")
    print(f"\n📝 Уникальные имена файлов:")
    print(f"   Первый:  {unique1.name}")
    print(f"   Второй:  {unique2.name}")
    
    # Cleanup
    import shutil
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
        print(f"\n🗑️  Удалена временная директория")


def main():
    """Запуск всех демонстраций"""
    print("\n" + "🚀" + "="*58 + "🚀")
    print("  ДЕМОНСТРАЦИЯ УЛУЧШЕНИЙ PremiumTTS 2026")
    print("🚀" + "="*58 + "🚀")
    
    try:
        demo_validation()
        demo_formatting()
        demo_text_processor()
        demo_language_detector()
        demo_path_utils()
        
        print("\n" + "="*60)
        print("✅ ВСЕ ДЕМОНСТРАЦИИ ЗАВЕРШЕНЫ УСПЕШНО!")
        print("="*60)
        print("\n📚 Смотрите документацию:")
        print("   - IMPROVEMENTS_2026.md - полное описание")
        print("   - UTILS_GUIDE.md       - руководство по утилитам")
        print("   - CHANGELOG_BRIEF.md   - краткое резюме")
        print()
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

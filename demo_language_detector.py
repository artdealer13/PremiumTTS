#!/usr/bin/env python3
"""
Демонстрация улучшенного Language Detector
Показывает уменьшение ложных переключений языка
"""

from app.language_detector import LanguageDetector

# Тестовые кейсы
test_cases = [
    # (текст, ожидаемое поведение)
    ("API мы используем", "✅ RU (нет переключения - API это loanword)"),
    ("мы используем API для работы", "✅ RU (техтермины в контексте)"),
    ("iPhone это отличный телефон", "✅ RU (бренды как заимствования)"),
    ("ok давай начнём", "✅ RU (ok - распространенное слово)"),
    ("COVID-19 пандемия изменила мир", "✅ RU (даже с цифрами)"),
    ("Hello, how are you?", "✅ EN (чистый английский)"),
    ("This is the test", "✅ EN (есть индикаторы: the, is)"),
    ("Привет мир!", "✅ RU (чистый русский)"),
    ("Привет. Hello there, my friend.", "✅ RU → EN (реальное переключение)"),
    ("Я изучаю языки. This is my hobby.", "✅ RU → EN (2 фразы)"),
]

print("="*80)
print(" ДЕМОНСТРАЦИЯ УЛУЧШЕННОГО LANGUAGE DETECTOR".center(80))
print("="*80)
print()
print("Философия: МЕНЬШЕ переключений = ЕСТЕСТВЕННЕЕ речь")
print()

detector = LanguageDetector()

print(f"{'Текст':<45} {'Сегменты':<15} {'Conf':<6} Комментарий")
print("-"*80)

for text, comment in test_cases:
    segments = detector.detect_segments(text)
    
    # Форматирование
    langs = " → ".join([s['language'] for s in segments])
    confidence = segments[0]['confidence'] if segments else 0
    num_segs = len(segments)
    
    # Статус
    if num_segs == 1:
        status = "✅"  # Хорошо - минимум переключений
    elif num_segs == 2:
        status = "✓"   # ОК - осмысленное переключение
    else:
        status = "⚠️"  # Много сегментов
    
    # Вывод
    segs_str = f"{langs} ({num_segs})"
    print(f"{status} {text:<43} {segs_str:<15} {confidence:.2f}   {comment}")

print()
print("="*80)
print(" КЛЮЧЕВЫЕ УЛУЧШЕНИЯ ".center(80))
print("="*80)
print("""
1. Анализ на уровне ФРАЗ, а не слов
   → "Привет API мир" = 1 сегмент вместо 3

2. Распознавание ЗАИМСТВОВАНИЙ
   → API, iPhone, COVID, email, ok - не триггерят переключение

3. Индикаторы АНГЛИЙСКОГО языка
   → the, is, are, was, this, that - точно английский

4. Соотношение КИРИЛЛИЦА/ЛАТИНИЦА
   → >70% кириллицы = русский (даже с loanwords)

5. Реальный CONFIDENCE SCORING
   → 0.5-0.95 вместо фиксированного 0.95

РЕЗУЛЬТАТ: Более естественная речь для TTS! 🎉
""")
print("="*80)

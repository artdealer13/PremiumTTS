#!/usr/bin/env python3
"""
Quick test to demonstrate language detector behavior.
Tests mixed language detection with real-world examples.
"""

from app.language_detector import LANGDETECT_AVAILABLE, LINGUA_AVAILABLE, LanguageDetector


def test_detection():
    detector = LanguageDetector()

    print("🇨🇭 Swiss-Precision Language Detector Test")
    print("=" * 60)
    if LINGUA_AVAILABLE:
        mode = "lingua"
    elif LANGDETECT_AVAILABLE:
        mode = "langdetect (Google)"
    else:
        mode = "regex fallback"
    print(f"Using: {mode}\n")

    # Test cases from simple to complex
    test_cases = [
        # Pure languages
        ("Привет, как дела?", "Should detect: Russian"),
        ("Hello, how are you?", "Should detect: English"),
        # Mixed with context
        ("Я использую iPhone для работы", "Should detect: Russian (loanword)"),
        ("This is a complete English sentence", "Should detect: English"),
        # Complex real-world examples
        ("Запущу тест на API сервере", "Should detect: Russian with tech terms"),
        ("The API endpoint returns JSON data", "Should detect: English"),
        # Tricky cases
        ("ok google", "Should detect: Russian (loanwords)"),
        ("I think this is correct", "Should detect: English (indicators)"),
        # Mixed language (should segment)
        ("Привет! Hello everyone!", "Should segment: RU + EN"),
        ("My name is Ivan. Я программист.", "Should segment: EN + RU"),
    ]

    for i, (text, expected) in enumerate(test_cases, 1):
        print(f"Test {i}: {expected}")
        print(f"Input: '{text}'")

        segments = detector.detect_segments(text)

        if len(segments) == 1:
            lang = segments[0]["language"]
            conf = segments[0]["confidence"]
            lang_name = "Russian" if lang == "ru-RU" else "English"
            print(f"Result: {lang_name} (confidence: {conf:.2f})")
        else:
            print(f"Result: {len(segments)} segments:")
            for j, seg in enumerate(segments, 1):
                lang_name = "Russian" if seg["language"] == "ru-RU" else "English"
                print(
                    f"  Segment {j}: {lang_name} (confidence: {seg['confidence']:.2f}) - '{seg['text'][:40]}...'"
                )

        print()

    print("=" * 60)
    print("✅ Detection test complete!")
    print("\nKey improvements with langdetect:")
    print("  • Google-quality language detection")
    print("  • Better confidence scores")
    print("  • Smarter loanword filtering")
    print("  • More reliable mixed-language segmentation")


if __name__ == "__main__":
    test_detection()

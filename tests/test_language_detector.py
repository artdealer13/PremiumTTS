"""Tests for language detector"""
import unittest
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.language_detector import LanguageDetector

class TestLanguageDetector(unittest.TestCase):
    """Test language detection"""
    
    def setUp(self):
        self.detector = LanguageDetector()
    
    def test_pure_russian(self):
        """Test pure Russian text"""
        text = "Привет, как дела?"
        segments = self.detector.detect_segments(text)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]['language'], 'ru-RU')
    
    def test_pure_english(self):
        """Test pure English text"""
        text = "Hello, how are you?"
        segments = self.detector.detect_segments(text)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]['language'], 'en-US')
    
    def test_mixed_simple(self):
        """Test simple mixed text"""
        text = "Привет! My name is John."
        segments = self.detector.detect_segments(text)
        self.assertGreater(len(segments), 1)
        # Should have both languages
        languages = [s['language'] for s in segments]
        self.assertIn('ru-RU', languages)
        self.assertIn('en-US', languages)
    
    def test_mixed_complex(self):
        """Test complex mixed text with real language switching"""
        # Changed: now using real English sentence (with "the", "is")
        # Single words like "English", "interesting" are treated as loanwords
        text = "Я изучаю языки. This is the English part. Это очень интересно."
        segments = self.detector.detect_segments(text)
        self.assertGreater(len(segments), 1, "Should detect multiple language segments")
        languages = [s['language'] for s in segments]
        self.assertIn('ru-RU', languages, "Should have Russian segment")
        self.assertIn('en-US', languages, "Should have English segment")
    
    def test_common_english_words(self):
        """Test detection of common English words"""
        text = "The book is on the table."
        segments = self.detector.detect_segments(text)
        self.assertEqual(segments[0]['language'], 'en-US')
    
    def test_short_english_words(self):
        """Test short English words like 'my', 'is'"""
        text = "My name is John."
        segments = self.detector.detect_segments(text)
        self.assertEqual(segments[0]['language'], 'en-US')

    def test_english_loanwords(self):
        """Test tech/common loanwords: english, team, api"""
        text = "We use the english language and team API."
        segments = self.detector.detect_segments(text)
        languages = [s['language'] for s in segments]
        self.assertIn('en-US', languages)

if __name__ == '__main__':
    unittest.main()

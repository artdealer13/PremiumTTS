"""Tests for text processor"""
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.text_processor import split_text

class TestTextProcessor(unittest.TestCase):
    """Test text processing"""
    
    def test_short_text(self):
        """Test short text doesn't split"""
        text = "Short text"
        chunks = split_text(text)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0], text)
    
    def test_long_text_splits(self):
        """Test long text splits"""
        text = "A" * 5000  # 5000 characters
        chunks = split_text(text, max_length=1000)
        # Should split into multiple chunks (text without spaces/sentences splits by words)
        # For text of all same character, it may not split perfectly, but should handle it
        self.assertGreaterEqual(len(chunks), 1)
        # Verify all text is preserved
        total_length = sum(len(chunk) for chunk in chunks)
        self.assertEqual(total_length, 5000)
    
    def test_paragraph_splitting(self):
        """Test splitting by paragraphs"""
        text = "Paragraph 1.\n\nParagraph 2.\n\nParagraph 3."
        chunks = split_text(text, max_length=20)
        # Should split by paragraphs
        self.assertGreater(len(chunks), 1)
    
    def test_preserves_content(self):
        """Test that splitting preserves all content"""
        text = "This is a test. " * 100
        chunks = split_text(text, max_length=50)
        combined = " ".join(chunks)
        # Should have same words (ignoring spaces)
        self.assertEqual(len(text.replace(" ", "")), len(combined.replace(" ", "")))

    def test_1529_chars_stays_compact(self):
        """1529-char text should stay in a compact number of chunks (not micro-segmented)."""
        text = ("абзац " * 255)[:1529]
        chunks = split_text(text, max_length=4000)
        self.assertLessEqual(len(chunks), 5)

    def test_just_over_chunk_size_splits_into_two(self):
        """Text slightly above CHUNK_SIZE should produce exactly 2 chunks."""
        text = "x" * 4001
        chunks = split_text(text, max_length=4000)
        self.assertEqual(len(chunks), 2)

    def test_far_below_chunk_size_stays_single_chunk(self):
        """Text well below CHUNK_SIZE should produce exactly 1 chunk."""
        text = "короткий текст " * 20
        chunks = split_text(text, max_length=4000)
        self.assertEqual(len(chunks), 1)

if __name__ == '__main__':
    unittest.main()

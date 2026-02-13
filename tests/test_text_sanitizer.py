"""Tests for TextSanitizer — input validation and sanitization."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.text_sanitizer import TextSanitizer
from app.exceptions import ValidationError


class TestTextSanitizer(unittest.TestCase):
    """Test TextSanitizer input validation and sanitization."""

    def setUp(self):
        self.sanitizer = TextSanitizer()

    # ========================================================================
    # SANITIZE TESTS
    # ========================================================================

    def test_sanitize_basic_text(self):
        """Basic text should pass through unchanged"""
        result = self.sanitizer.sanitize("Hello world")
        self.assertEqual(result, "Hello world")

    def test_sanitize_removes_control_chars(self):
        """Control characters should be removed"""
        text_with_controls = "Hello\x00\x01\x02World"
        result = self.sanitizer.sanitize(text_with_controls)
        self.assertEqual(result, "HelloWorld")

    def test_sanitize_normalizes_whitespace(self):
        """Multiple spaces should be normalized to single space"""
        text = "Hello    world   test"
        result = self.sanitizer.sanitize(text)
        self.assertEqual(result, "Hello world test")

    def test_sanitize_removes_tabs_and_newlines(self):
        """Tabs and newlines should be converted to spaces"""
        text = "Hello\t\n\nworld\r\ntest"
        result = self.sanitizer.sanitize(text)
        self.assertEqual(result, "Hello world test")

    def test_sanitize_strips_leading_trailing_spaces(self):
        """Leading and trailing spaces should be removed"""
        text = "   Hello world   "
        result = self.sanitizer.sanitize(text)
        self.assertEqual(result, "Hello world")

    def test_sanitize_empty_text_raises_error(self):
        """Empty text should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.sanitize("")
        self.assertIn("пустым", ctx.exception.user_message.lower())

    def test_sanitize_only_spaces_raises_error(self):
        """Text with only spaces should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.sanitize("    ")
        self.assertIn("спецсимвол", ctx.exception.user_message.lower())

    def test_sanitize_only_controls_raises_error(self):
        """Text with only control characters should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.sanitize("\x00\x01\x02\t\n")
        self.assertIn("спецсимвол", ctx.exception.user_message.lower())

    def test_sanitize_max_length_enforced(self):
        """Text longer than max_length should raise ValidationError"""
        long_text = "a" * 1000
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.sanitize(long_text, max_length=100)
        self.assertIn("длинный", ctx.exception.user_message.lower())
        self.assertIn("100", ctx.exception.user_message)

    def test_sanitize_max_length_not_enforced_when_none(self):
        """When max_length is None, no length check should be performed"""
        long_text = "a" * 100000
        result = self.sanitizer.sanitize(long_text, max_length=None)
        self.assertEqual(len(result), 100000)

    def test_sanitize_cyrillic_text(self):
        """Cyrillic text should be preserved"""
        text = "Привет мир"
        result = self.sanitizer.sanitize(text)
        self.assertEqual(result, "Привет мир")

    def test_sanitize_mixed_language(self):
        """Mixed Russian and English should work"""
        text = "Hello Привет мир world"
        result = self.sanitizer.sanitize(text)
        self.assertEqual(result, "Hello Привет мир world")

    def test_sanitize_special_punctuation(self):
        """Punctuation should be preserved"""
        text = "Hello, world! How are you?"
        result = self.sanitizer.sanitize(text)
        self.assertEqual(result, "Hello, world! How are you?")

    # ========================================================================
    # VALIDATE_VOICE TESTS
    # ========================================================================

    def test_validate_voice_valid(self):
        """Valid voice should be returned lowercase and stripped"""
        result = self.sanitizer.validate_voice("Oksana", ["oksana", "alena"])
        self.assertEqual(result, "oksana")

    def test_validate_voice_strips_whitespace(self):
        """Voice name should be stripped and lowercased"""
        result = self.sanitizer.validate_voice("  ALENA  ", ["oksana", "alena"])
        self.assertEqual(result, "alena")

    def test_validate_voice_empty_raises_error(self):
        """Empty voice should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.validate_voice("", ["oksana"])
        self.assertIn("голос", ctx.exception.user_message.lower())

    def test_validate_voice_not_in_list_raises_error(self):
        """Voice not in allowed list should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.validate_voice("unknown", ["oksana", "alena"])
        self.assertIn("unknown", ctx.exception.user_message.lower())
        self.assertIn("oksana", ctx.exception.user_message.lower())

    def test_validate_voice_none_raises_error(self):
        """None as voice should raise ValidationError"""
        with self.assertRaises(ValidationError):
            self.sanitizer.validate_voice(None, ["oksana"])

    # ========================================================================
    # VALIDATE_FORMAT TESTS
    # ========================================================================

    def test_validate_format_valid(self):
        """Valid format should be returned lowercase and stripped"""
        result = self.sanitizer.validate_format("MP3", ["mp3", "oggopus"])
        self.assertEqual(result, "mp3")

    def test_validate_format_strips_whitespace(self):
        """Format should be stripped and lowercased"""
        result = self.sanitizer.validate_format("  OggOpus  ", ["mp3", "oggopus"])
        self.assertEqual(result, "oggopus")

    def test_validate_format_empty_raises_error(self):
        """Empty format should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.validate_format("", ["mp3"])
        self.assertIn("формат", ctx.exception.user_message.lower())

    def test_validate_format_not_in_list_raises_error(self):
        """Format not in allowed list should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.validate_format("wav", ["mp3", "oggopus"])
        self.assertIn("wav", ctx.exception.user_message.lower())
        self.assertIn("mp3", ctx.exception.user_message.lower())

    # ========================================================================
    # VALIDATE_SAMPLE_RATE TESTS
    # ========================================================================

    def test_validate_sample_rate_valid(self):
        """Valid sample rate should be returned stripped"""
        result = self.sanitizer.validate_sample_rate("48000", ["48000", "16000"])
        self.assertEqual(result, "48000")

    def test_validate_sample_rate_strips_whitespace(self):
        """Sample rate should be stripped"""
        result = self.sanitizer.validate_sample_rate("  16000  ", ["48000", "16000"])
        self.assertEqual(result, "16000")

    def test_validate_sample_rate_empty_raises_error(self):
        """Empty sample rate should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.validate_sample_rate("", ["48000"])
        self.assertIn("sample rate", ctx.exception.user_message.lower())

    def test_validate_sample_rate_not_in_list_raises_error(self):
        """Sample rate not in allowed list should raise ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.sanitizer.validate_sample_rate("44100", ["48000", "16000"])
        self.assertIn("44100", ctx.exception.user_message.lower())
        self.assertIn("48000", ctx.exception.user_message.lower())

    def test_validate_sample_rate_invalid_type_raises_error(self):
        """Non-string sample rate should raise ValidationError"""
        with self.assertRaises(ValidationError):
            self.sanitizer.validate_sample_rate(None, ["48000"])


if __name__ == "__main__":
    unittest.main()

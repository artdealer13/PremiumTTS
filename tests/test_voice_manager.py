"""Tests for voice manager"""
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.voice_manager import VoiceManager

class TestVoiceManager(unittest.TestCase):
    """Test voice management"""
    
    def setUp(self):
        self.manager = VoiceManager()
    
    def test_get_russian_voice(self):
        """Test getting Russian voice"""
        voice = self.manager.get_voice_for_language('oksana', 'ru-RU')
        self.assertEqual(voice, 'oksana')
    
    def test_get_english_voice(self):
        """Test getting English voice"""
        voice = self.manager.get_voice_for_language('john', 'en-US')
        self.assertEqual(voice, 'john')
    
    def test_default_voice_russian(self):
        """Test default voice for Russian"""
        voice = self.manager.get_voice_for_language('unknown', 'ru-RU')
        self.assertEqual(voice, 'oksana')  # Default
    
    def test_default_voice_english(self):
        """Test default voice for English"""
        voice = self.manager.get_voice_for_language('unknown', 'en-US')
        self.assertEqual(voice, 'john')  # Default
    
    def test_voice_definitions(self):
        """Test voice definitions structure - only premium voices now"""
        definitions = self.manager.get_voice_definitions()
        self.assertIn('ru-RU', definitions)
        self.assertIn('en-US', definitions)
        # Only premium voices are returned now
        self.assertIn('premium', definitions['ru-RU'])
        self.assertIn('premium', definitions['en-US'])
        # Should have at least one premium voice
        self.assertGreater(len(definitions['ru-RU']['premium']), 0)
        self.assertGreater(len(definitions['en-US']['premium']), 0)

if __name__ == '__main__':
    unittest.main()

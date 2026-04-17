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
        voice = self.manager.get_voice_for_language("oksana", "ru-RU")
        # oksana is no longer in RU catalog; manager falls back to stable default.
        self.assertEqual(voice, "marina")

    def test_legacy_ru_aliases_are_canonicalized(self):
        self.assertEqual(self.manager.get_voice_for_language("jane", "ru-RU"), "marina")

    def test_get_english_voice(self):
        """Test getting English voice"""
        voice = self.manager.get_voice_for_language("john", "en-US")
        self.assertEqual(voice, "john")

    def test_default_voice_russian(self):
        """Test default voice for Russian"""
        voice = self.manager.get_voice_for_language("unknown", "ru-RU")
        self.assertEqual(voice, "marina")  # Default

    def test_default_voice_english(self):
        """Test default voice for English"""
        voice = self.manager.get_voice_for_language("unknown", "en-US")
        self.assertEqual(voice, "john")  # Default

    def test_voice_definitions(self):
        """Test voice definitions structure"""
        definitions = self.manager.get_voice_definitions()
        self.assertIn("ru-RU", definitions)
        self.assertIn("en-US", definitions)
        self.assertIn("voices", definitions["ru-RU"])
        self.assertIn("voices", definitions["en-US"])
        self.assertGreater(len(definitions["ru-RU"]["voices"]), 0)
        self.assertGreater(len(definitions["en-US"]["voices"]), 0)

    def test_voice_definitions_include_extended_ru_catalog(self):
        """RU catalog should expose best voices with one reliable backup."""
        definitions = self.manager.get_voice_definitions()
        ru_voice_ids = {voice["id"] for voice in definitions["ru-RU"]["voices"]}
        ru_backup_by_id = {
            voice["id"]: bool(voice.get("backup")) for voice in definitions["ru-RU"]["voices"]
        }

        self.assertIn("alena", ru_voice_ids)
        self.assertIn("dasha", ru_voice_ids)
        self.assertIn("kirill", ru_voice_ids)
        self.assertIn("marina", ru_voice_ids)
        self.assertIn("alexander", ru_voice_ids)
        self.assertFalse(ru_backup_by_id["alexander"])
        self.assertFalse(ru_backup_by_id["alena"])
        self.assertNotIn("jane", ru_voice_ids)
        self.assertNotIn("oksana", ru_voice_ids)
        self.assertNotIn("ermil", ru_voice_ids)
        self.assertNotIn("filipp", ru_voice_ids)
        self.assertNotIn("masha", ru_voice_ids)
        self.assertNotIn("lera", ru_voice_ids)

    def test_ru_voice_map_exact_contract_regression_guard(self):
        """RU voice map contract should stay explicit to catch silent catalog drifts."""
        ru_map = self.manager.VOICE_MAP["ru-RU"]
        self.assertEqual(set(ru_map.keys()), {"alena", "marina", "dasha", "kirill", "alexander"})
        self.assertEqual(self.manager.DEFAULT_VOICES["ru-RU"], "marina")


if __name__ == "__main__":
    unittest.main()

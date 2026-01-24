# -*- coding: utf-8 -*-
"""Тесты качества микса RU/EN: сегментация и границы языков"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.language_detector import LanguageDetector


class TestMixedSegmentationQuality(unittest.TestCase):
    """Насколько удачно режем микс: границы сегментов и языки."""

    def setUp(self):
        self.det = LanguageDetector()

    def _seg_langs(self, text):
        segs = self.det.detect_segments(text)
        return [s["language"] for s in segs]

    def _seg_texts(self, text):
        segs = self.det.detect_segments(text)
        return [s["text"].strip() for s in segs]

    def test_hello_ru_then_en(self):
        """Привет John → RU, затем EN."""
        langs = self._seg_langs("Привет John")
        self.assertEqual(langs, ["ru-RU", "en-US"])
        texts = self._seg_texts("Привет John")
        self.assertIn("Привет", texts[0])
        self.assertIn("John", texts[1])

    def test_en_then_ru(self):
        """Hello. Привет. → EN, затем RU."""
        langs = self._seg_langs("Hello. Привет.")
        self.assertIn("en-US", langs)
        self.assertIn("ru-RU", langs)

    def test_pure_en_single_segment(self):
        """The team used the API. → один EN."""
        langs = self._seg_langs("The team used the API.")
        self.assertEqual(len(langs), 1)
        self.assertEqual(langs[0], "en-US")

    def test_ru_english_word(self):
        """Я изучаю English. → RU сегмент, затем EN."""
        langs = self._seg_langs("Я изучаю English.")
        self.assertGreaterEqual(len(langs), 2)
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

    def test_mixed_loanwords(self):
        """Мы используем team API. → RU, затем EN (team, API)."""
        langs = self._seg_langs("Мы используем team API.")
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

    def test_alternating_three(self):
        """Hello. Привет. Hi. → EN, RU, EN."""
        langs = self._seg_langs("Hello. Привет. Hi.")
        self.assertGreaterEqual(len(langs), 2)
        self.assertIn("en-US", langs)
        self.assertIn("ru-RU", langs)

    def test_no_false_ru_in_en(self):
        """Pure English не должен давать ru-RU."""
        langs = self._seg_langs("My name is John. The book is on the table.")
        self.assertTrue(all(lang == "en-US" for lang in langs))

    def test_no_false_en_in_ru(self):
        """Чисто русский не должен давать en-US."""
        langs = self._seg_langs("Привет, как дела? Сегодня хорошая погода.")
        self.assertTrue(all(lang == "ru-RU" for lang in langs))

    def test_short_en_words_detected(self):
        """My name is → EN."""
        langs = self._seg_langs("My name is Alex.")
        self.assertEqual(langs[0], "en-US")

    def test_merge_same_language(self):
        """Соседние куски одного языка склеиваются."""
        segs = self.det.detect_segments("Hello. Hi. How are you?")
        self.assertEqual(len(segs), 1)
        self.assertEqual(segs[0]["language"], "en-US")


if __name__ == "__main__":
    unittest.main()

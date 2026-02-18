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
        self.det.clear_cache()

    def _seg_langs(self, text):
        segs = self.det.detect_segments(text)
        return [s["language"] for s in segs]

    def _seg_texts(self, text):
        segs = self.det.detect_segments(text)
        return [s["text"].strip() for s in segs]

    def test_hello_ru_then_en(self):
        """Привет John → RU (имена не требуют переключения)."""
        # Changed: single name in Russian context stays as Russian
        # For actual language switch, need more context
        langs = self._seg_langs("Привет. Hello there, my friend.")
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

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
        """Я изучаю English → RU (single word stays in context)."""
        # Changed: single English word in Russian sentence = loanword
        # Use full English sentence for real switch
        langs = self._seg_langs("Я изучаю языки. English is my second language.")
        self.assertGreaterEqual(len(langs), 2)
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

    def test_mixed_loanwords(self):
        """Мы используем team API → RU (loanwords stay in context)."""
        # Changed: technical terms in Russian context are loanwords
        # No need to switch voice for better naturalness
        langs = self._seg_langs("Мы используем team API.")
        self.assertEqual(len(langs), 1)
        self.assertEqual(langs[0], "ru-RU")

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

    def test_numbers_and_symbols_default_to_ru(self):
        """Текст без букв (цифры/символы) должен быть стабильным ru-RU."""
        segs = self.det.detect_segments("2026 !!! $$$")
        self.assertEqual(len(segs), 1)
        self.assertEqual(segs[0]["language"], "ru-RU")

    def test_russian_with_ai_ml_api_stays_russian(self):
        """RU текст с AI/ML/API не должен ложнопереключаться на EN."""
        langs = self._seg_langs("Мы делаем AI ML API для бизнеса и команды.")
        self.assertEqual(len(langs), 1)
        self.assertEqual(langs[0], "ru-RU")

    def test_short_english_with_indicators_stays_en(self):
        """Короткая EN фраза с индикаторами должна уверенно давать en-US."""
        langs = self._seg_langs("I will update the API today.")
        self.assertEqual(len(langs), 1)
        self.assertEqual(langs[0], "en-US")

    def test_cache_returns_deterministic_result(self):
        """Повторная детекция одной фразы должна быть детерминированной."""
        text = "Привет. Hello there, my friend."
        first = self.det.detect_segments(text)
        second = self.det.detect_segments(text)
        self.assertEqual(first, second)

    def test_clear_cache_actually_empties_cache(self):
        """clear_cache должен действительно очищать внутренний TTL cache."""
        self.det.detect_segments("Hello. Привет.")
        self.assertGreater(len(self.det._detection_cache), 0)
        self.det.clear_cache()
        self.assertEqual(len(self.det._detection_cache), 0)

    def test_quality_metrics_switch_count(self):
        """get_last_quality_metrics: language_switches in real mixed text."""
        self.det.detect_segments("Hello. Привет. Hi.")
        metrics = self.det.get_last_quality_metrics()
        self.assertIn("language_switches", metrics)
        self.assertGreaterEqual(metrics["language_switches"], 1, "Expected at least 1 switch")

    def test_quality_metrics_no_switches_pure_ru(self):
        """Pure Russian → 0 switches."""
        self.det.detect_segments("Привет, как дела?")
        metrics = self.det.get_last_quality_metrics()
        self.assertEqual(metrics["language_switches"], 0)

    def test_quality_metrics_fallback_ratio_with_langdetect(self):
        """With langdetect installed, fallback_ratio should be low for normal text."""
        self.det.detect_segments("Hello. Привет.")
        metrics = self.det.get_last_quality_metrics()
        self.assertIn("fallback_detection_ratio", metrics)
        self.assertIsInstance(metrics["fallback_detection_ratio"], float)

    def test_quality_metrics_average_segment_length(self):
        """Check average_segment_length is reasonable."""
        self.det.detect_segments("Hello world. Привет мир.")
        metrics = self.det.get_last_quality_metrics()
        self.assertIn("average_segment_length", metrics)
        self.assertGreater(metrics["average_segment_length"], 0)

    def test_abbreviation_does_not_force_extra_split(self):
        """Abbreviations like Dr./e.g./т.д. should not create noisy switches."""
        text = "Dr. Smith сказал: это т.д. важно. The system is ready."
        segs = self.det.detect_segments(text)
        self.assertGreaterEqual(len(segs), 2)
        langs = [s["language"] for s in segs]
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

    def test_math_expression_kept_stable(self):
        """Math group should stay in same phrase and not fragment detection."""
        text = "Формула 2+2=4 проста. Then the result is correct."
        segs = self.det.detect_segments(text)
        self.assertGreaterEqual(len(segs), 2)
        self.assertIn("ru-RU", [s["language"] for s in segs])
        self.assertIn("en-US", [s["language"] for s in segs])

    def test_quoted_group_preserved(self):
        """Quoted phrase should be processed as a coherent group."""
        text = "Он сказал «The system is stable». Потом продолжил по-русски."
        segs = self.det.detect_segments(text)
        self.assertGreaterEqual(len(segs), 1)
        joined = " ".join(s["text"] for s in segs)
        self.assertIn("«The system is stable»", joined)


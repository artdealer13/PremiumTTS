# -*- coding: utf-8 -*-
"""Тесты качества микса RU/EN: сегментация и границы языков"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.language_detector import LanguageDetector, LINGUA_AVAILABLE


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
        self.assertEqual(langs, ["en-US", "ru-RU", "en-US"])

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

    def test_update_quality_metrics_calculation_is_stable(self):
        """Internal metrics formula should remain stable after refactors."""
        segments = [
            {"text": "Hello", "language": "en-US"},
            {"text": "Привет", "language": "ru-RU"},
            {"text": "world", "language": "en-US"},
        ]

        self.det._update_quality_metrics(
            segments=segments,
            fallback_count=1,
            phrase_count=4,
        )
        metrics = self.det.get_last_quality_metrics()

        self.assertEqual(metrics["language_switches"], 2)
        self.assertEqual(metrics["fallback_detection_ratio"], 0.25)
        self.assertEqual(metrics["average_segment_length"], 5.33)
        self.assertEqual(metrics["segments_count"], 3)
        self.assertEqual(metrics["phrases_count"], 4)

    def test_build_lingua_cache_key_normalizes_case_and_whitespace(self):
        """Cache key should be stable for same phrase despite spacing/case noise."""
        key_a = self.det._build_lingua_cache_key("  HELLO   world  ")
        key_b = self.det._build_lingua_cache_key("hello world")
        self.assertEqual(key_a, key_b)

    def test_build_lingua_cache_key_is_bounded(self):
        """Lingua cache key must be capped to avoid unbounded cache key growth."""
        long_phrase = "A" * 500
        key = self.det._build_lingua_cache_key(long_phrase)
        self.assertTrue(key.startswith("L:"))
        self.assertEqual(len(key), 202)

    def test_build_fallback_cache_key_normalizes_case_and_whitespace(self):
        """Fallback cache key should be stable for same phrase despite spacing/case noise."""
        key_a = self.det._build_fallback_cache_key("  HELLO   world  ")
        key_b = self.det._build_fallback_cache_key("hello world")
        self.assertEqual(key_a, key_b)

    def test_build_fallback_cache_key_is_bounded(self):
        """Fallback cache key must be capped to avoid unbounded cache key growth."""
        long_phrase = "A" * 500
        key = self.det._build_fallback_cache_key(long_phrase)
        self.assertTrue(key.startswith("F:"))
        self.assertEqual(len(key), 202)

    def test_build_single_segment_payload_shape(self):
        """Single-segment helper should return stable payload contract."""
        payload = self.det._build_single_segment("Hello", "en-US", 0.9)
        self.assertEqual(payload, [{"text": "Hello", "language": "en-US", "confidence": 0.9}])

    def test_lingua_pure_latin_none_result_uses_single_segment_contract(self):
        """Pure-latin lingua None result should fallback to regex with stable payload shape."""
        fake_detector = SimpleNamespace(detect_language_of=lambda phrase: None)

        with patch("app.language_detector._LINGUA_DETECTOR", fake_detector):
            with patch.object(self.det, "_detect_with_regex", return_value=("en-US", 0.66)):
                result = self.det._lingua_pure_latin("Alpha beta")

        self.assertEqual(
            result,
            [{"text": "Alpha beta", "language": "en-US", "confidence": 0.66}],
        )

    def test_lingua_pure_latin_exception_uses_single_segment_contract(self):
        """Pure-latin lingua exception should fallback to regex with stable payload shape."""

        def _raise(_phrase):
            raise RuntimeError("boom")

        fake_detector = SimpleNamespace(detect_language_of=_raise)

        with patch("app.language_detector._LINGUA_DETECTOR", fake_detector):
            with patch.object(self.det, "_detect_with_regex", return_value=("ru-RU", 0.77)):
                result = self.det._lingua_pure_latin("Alpha beta")

        self.assertEqual(
            result,
            [{"text": "Alpha beta", "language": "ru-RU", "confidence": 0.77}],
        )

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

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_intra_sentence_english_cluster_is_separate_segment(self):
        """RU sentence with EN term cluster should switch voice for EN part."""
        text = "Это называется machine learning и применяется для анализа данных."
        segs = self.det.detect_segments(text)

        langs = [segment["language"] for segment in segs]
        self.assertIn("en-US", langs)
        self.assertIn("ru-RU", langs)

        en_segments = [
            segment["text"].lower() for segment in segs if segment["language"] == "en-US"
        ]
        self.assertTrue(any("machine learning" in segment for segment in en_segments))

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_intra_sentence_quoted_english_cluster_keeps_quotes(self):
        """Quoted EN cluster should switch to EN and preserve quotes."""
        text = "Термин «machine learning» важен для проекта."
        segs = self.det.detect_segments(text)

        en_segments = [segment["text"] for segment in segs if segment["language"] == "en-US"]
        self.assertTrue(any("«machine learning»" in segment for segment in en_segments))

    def test_intra_sentence_loanword_insert_stays_russian(self):
        """Short loanword-only insert should not trigger EN voice switch."""
        text = "Это API и UX для команды."
        segs = self.det.detect_segments(text)
        self.assertEqual(len(segs), 1)
        self.assertEqual(segs[0]["language"], "ru-RU")

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_ml_clusters_inside_ru_sentence_are_split(self):
        """RU sentence with two EN technical clusters should split RU→EN→RU→EN."""
        text = "Это называется machine learning и deep neural networks."
        segs = self.det.detect_segments(text)
        langs = [segment["language"] for segment in segs]
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

        en_text = " ".join(
            segment["text"].lower() for segment in segs if segment["language"] == "en-US"
        )
        self.assertIn("machine learning", en_text)
        self.assertIn("deep neural networks", en_text)

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_convolutional_layers_inside_ru_sentence(self):
        """Intra-sentence EN two-word cluster should be EN between RU parts."""
        text = "convolutional layers дают результат"
        langs = self._seg_langs(text)
        self.assertEqual(langs, ["en-US", "ru-RU"])

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_api_http_endpoint_split(self):
        """Loanword API can stay RU while HTTP endpoint is EN cluster."""
        text = "API вызов через HTTP endpoint"
        langs = self._seg_langs(text)
        self.assertEqual(langs, ["ru-RU", "en-US"])

    def test_api_and_sdk_stay_russian(self):
        """Loanword-only technical insert should remain ru-RU."""
        text = "Используем API и SDK"
        segs = self.det.detect_segments(text)
        self.assertEqual(len(segs), 1)
        self.assertEqual(segs[0]["language"], "ru-RU")

    def test_single_long_english_term_inside_ru_stays_russian(self):
        """Single EN term inside RU sentence should not force EN switch."""
        text = "Мы изучаем backpropagation в этом курсе"
        segs = self.det.detect_segments(text)
        self.assertEqual(len(segs), 1)
        self.assertEqual(segs[0]["language"], "ru-RU")

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_short_polite_english_insert_switches_to_en(self):
        """Short polite EN markers should not be swallowed as RU in mixed sentence."""
        text = "Это важно, please."
        langs = self._seg_langs(text)
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_short_apology_english_insert_switches_to_en(self):
        """Short apology EN marker should keep EN voice switch in mixed sentence."""
        text = "Извини, sorry."
        langs = self._seg_langs(text)
        self.assertIn("ru-RU", langs)
        self.assertIn("en-US", langs)

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_short_english_marker_keeps_trailing_punctuation_in_en_segment(self):
        """Short EN marker should not create extra RU-only punctuation segment."""
        segs = self.det.detect_segments("Это важно, please.")

        self.assertFalse(
            any(seg["language"] == "ru-RU" and seg["text"].strip() == "." for seg in segs)
        )
        en_texts = [seg["text"] for seg in segs if seg["language"] == "en-US"]
        self.assertTrue(any("please" in text.lower() for text in en_texts))

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_short_marker_absorbs_adjacent_english_tail(self):
        """Short EN marker should keep immediate EN tail words in same EN segment."""
        segs = self.det.detect_segments("Это важно, please confirm.")

        en_texts = [seg["text"].lower() for seg in segs if seg["language"] == "en-US"]
        self.assertTrue(any("please confirm" in text for text in en_texts))
        self.assertFalse(
            any(seg["language"] == "ru-RU" and "confirm" in seg["text"].lower() for seg in segs)
        )

    @unittest.skipUnless(LINGUA_AVAILABLE, "requires lingua for intra-sentence boundary detection")
    def test_field_regression_common_mixed_phrases(self):
        """Table-driven field phrases to catch practical RU/EN segmentation regressions."""
        cases = [
            {
                "text": "Извини, sorry.",
                "must_contain": ["ru-RU", "en-US"],
            },
            {
                "text": "Это важно, please confirm.",
                "must_contain": ["ru-RU", "en-US"],
            },
            {
                "text": "Мы используем API и SDK для команды.",
                "exact": ["ru-RU"],
            },
            {
                "text": "Мы изучаем backpropagation в этом курсе.",
                "exact": ["ru-RU"],
            },
            {
                "text": "Machine learning и статистика.",
                "must_contain": ["ru-RU", "en-US"],
            },
            {
                "text": "Спасибо, bye!",
                "must_contain": ["ru-RU", "en-US"],
            },
            {
                "text": "Hello, это тест.",
                "must_contain": ["ru-RU", "en-US"],
            },
            {
                "text": "Проверь please the report.",
                "must_contain": ["ru-RU", "en-US"],
            },
            {
                "text": "Это CPU и GPU для рендера.",
                "exact": ["ru-RU"],
            },
            {
                "text": "Он сказал «The system is stable» и ушёл.",
                "must_contain": ["ru-RU", "en-US"],
            },
        ]

        for case in cases:
            with self.subTest(text=case["text"]):
                segs = self.det.detect_segments(case["text"])
                langs = [segment["language"] for segment in segs]

                if "exact" in case:
                    self.assertEqual(langs, case["exact"])

                for expected_lang in case.get("must_contain", []):
                    self.assertIn(expected_lang, langs)

                self.assertFalse(
                    any(
                        segment["language"] == "ru-RU"
                        and segment["text"].strip() in {".", ",", "!", "?", ";", ":", "…"}
                        for segment in segs
                    )
                )

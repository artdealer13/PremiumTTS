"""
Language detection for mixed Russian/English text.

Primary engine: lingua-language-detector
  - detect_multiple_languages_of() natively finds RU/EN boundaries
    inside a single sentence — no manual regex cluster extraction needed.

Fallback: regex character-ratio analysis (no external deps).
"""

import re
from typing import List, Dict, Any, Tuple

from loguru import logger
from cachetools import TTLCache

from .settings import settings

# ── lingua (primary engine) ──────────────────────────────────────────────────
try:
    from lingua import Language, LanguageDetectorBuilder

    _LINGUA_DETECTOR = (
        LanguageDetectorBuilder.from_languages(Language.RUSSIAN, Language.ENGLISH)
        .with_preloaded_language_models()
        .build()
    )
    LINGUA_AVAILABLE = True
    logger.info("lingua-language-detector loaded — intra-sentence RU/EN detection active")
except Exception:
    _LINGUA_DETECTOR = None
    LINGUA_AVAILABLE = False
    logger.warning("lingua not available — falling back to regex detection")

# ── langdetect (legacy fallback, used only if lingua absent) ──────────────────
try:
    from langdetect import detect_langs, DetectorFactory

    DetectorFactory.seed = 0
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False


class LanguageDetector:
    """
    Bilingual RU/EN detector for TTS segmentation.

    Pipeline:
      1. Split text into sentences (_split_into_phrases).
      2. For each sentence, ask lingua for language spans
         (detect_multiple_languages_of → natively splits "Это machine learning
         алгоритм" into RU + EN + RU spans).
      3. Post-filter: EN spans that contain only loanwords (API, ok, wifi…)
         are collapsed back to Russian so the RU voice reads them naturally.
      4. Adjacent same-language spans are merged.
      5. Regex fallback when lingua is unavailable.
    """

    # ── Loanwords: Latin words commonly read in Russian TTS context ───────────
    LOANWORDS: frozenset = frozenset(
        {
            # Tech / brand names always pronounced in Russian context
            "api",
            "app",
            "web",
            "email",
            "login",
            "online",
            "offline",
            "wifi",
            "bluetooth",
            "iphone",
            "android",
            "windows",
            "mac",
            "ios",
            "google",
            "youtube",
            "pdf",
            "jpeg",
            "mp3",
            "html",
            "css",
            "javascript",
            "python",
            "github",
            "linux",
            "ubuntu",
            # Two-letter abbreviations that are read letter-by-letter in RU
            "ok",
            "okay",
            "it",
            "ai",
            "ml",
            "pc",
            "usb",
            "ssd",
            "ram",
            "cpu",
            "gpu",
            "ceo",
            "hr",
            "pr",
            "qa",
            "ux",
            "ui",
            "seo",
            "crm",
            "vpn",
            "ip",
            "id",
            "sdk",
            # Common brand/service names
            "covid",
            "zoom",
            "skype",
            "telegram",
            "whatsapp",
            "tiktok",
        }
    )

    # Pure English function words — strong signal that text is real English
    ENGLISH_INDICATORS: frozenset = frozenset(
        {
            "the",
            "is",
            "are",
            "was",
            "were",
            "have",
            "has",
            "had",
            "will",
            "would",
            "this",
            "that",
            "these",
            "those",
            "which",
            "what",
            "where",
            "when",
            "how",
            "i",
            "you",
            "he",
            "she",
            "we",
            "they",
            "my",
            "your",
            "his",
            "her",
            "a",
            "an",
            "of",
            "in",
            "on",
            "at",
            "to",
            "for",
            "with",
            "by",
            "from",
            "not",
            "but",
            "and",
            "or",
            "if",
            "then",
            "than",
            "so",
            "as",
        }
    )

    ENGLISH_SHORT_STANDALONE: frozenset = frozenset(
        {"hi", "hello", "yes", "no", "please", "sorry", "thanks", "bye"}
    )

    # ── Compiled patterns ─────────────────────────────────────────────────────
    CYRILLIC_PATTERN = re.compile(r"[а-яёА-ЯЁ]")
    LATIN_PATTERN = re.compile(r"[a-zA-Z]")
    SENTENCE_SPLIT = re.compile(r"[.!?]+\s+|[.!?]+$|[\n]{2,}")
    ABBREVIATION_PATTERN = re.compile(
        r"\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|vs|etc|e\.g|i\.e|т\.д|т\.п|г|ул|рис|см)\."
    )
    MULTI_DOT_ABBREVIATION_PATTERN = re.compile(r"\b(?:[A-Za-zА-Яа-яЁё]\.){2,}")
    MATH_EXPR_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\s*[+\-*/=]\s*\d+(?:[.,]\d+)?\b")
    QUOTED_GROUP_PATTERN = re.compile(r'[«""][^»""]+[»""]')

    # Shared TTL cache (class-level) for whole-phrase results
    _detection_cache: TTLCache = TTLCache(
        maxsize=settings.mixed_langdetect_cache_size,
        ttl=settings.mixed_langdetect_cache_ttl,
    )

    def __init__(self) -> None:
        self._min_en_cluster_chars: int = max(
            3, getattr(settings, "mixed_min_en_cluster_chars", 10)
        )
        self._min_en_cluster_words: int = max(1, getattr(settings, "mixed_min_en_cluster_words", 2))
        self._last_quality_metrics: Dict[str, Any] = {
            "language_switches": 0,
            "fallback_detection_ratio": 0.0,
            "average_segment_length": 0.0,
            "segments_count": 0,
            "phrases_count": 0,
        }
        mode = "lingua" if LINGUA_AVAILABLE else ("langdetect" if LANGDETECT_AVAILABLE else "regex")
        logger.info(f"LanguageDetector initialised — engine: {mode}")

    # ═════════════════════════════════════════════════════════════════════════
    # Public API
    # ═════════════════════════════════════════════════════════════════════════

    def detect_segments(self, text: str) -> List[Dict[str, Any]]:
        """
        Return language segments for *text*.

        Each segment: {"text": str, "language": "ru-RU"|"en-US", "confidence": float}
        """
        if not text or not text.strip():
            return []

        phrases = self._split_into_phrases(text)
        if not phrases:
            return []

        segments: List[Dict[str, Any]] = []
        fallback_count = 0
        phrase_count = 0

        for phrase in phrases:
            phrase = phrase.strip()
            if not phrase:
                continue
            phrase_count += 1

            if LINGUA_AVAILABLE:
                subsegments, used_fallback = self._lingua_segments(phrase)
            else:
                lang, conf = self._detect_fallback(phrase)
                subsegments = self._build_single_segment(phrase, lang, conf)
                used_fallback = True

            fallback_count += int(used_fallback)
            for seg in subsegments:
                self._append_or_merge(segments, seg["text"], seg["language"], seg["confidence"])

        if len(segments) > 1:
            logger.debug(f"detect_segments → {len(segments)} segments")

        self._update_quality_metrics(
            segments=segments,
            fallback_count=fallback_count,
            phrase_count=phrase_count,
        )
        return segments

    def _update_quality_metrics(
        self,
        segments: List[Dict[str, Any]],
        fallback_count: int,
        phrase_count: int,
    ) -> None:
        """Compute and persist quality metrics for the latest detect_segments call."""
        switch_count = sum(
            1
            for i in range(1, len(segments))
            if segments[i]["language"] != segments[i - 1]["language"]
        )
        avg_len = sum(len(s["text"]) for s in segments) / len(segments) if segments else 0.0

        self._last_quality_metrics = {
            "language_switches": switch_count,
            "fallback_detection_ratio": round(fallback_count / phrase_count, 3)
            if phrase_count
            else 0.0,
            "average_segment_length": round(avg_len, 2),
            "segments_count": len(segments),
            "phrases_count": phrase_count,
        }

    @staticmethod
    def _build_single_segment(text: str, language: str, confidence: float) -> List[Dict[str, Any]]:
        """Build normalized single-segment payload used by fallback code paths."""
        return [{"text": text, "language": language, "confidence": confidence}]

    def get_last_quality_metrics(self) -> Dict[str, Any]:
        return dict(self._last_quality_metrics)

    def clear_cache(self) -> None:
        self._detection_cache.clear()
        logger.debug("LanguageDetector cache cleared")

    @staticmethod
    def _build_lingua_cache_key(phrase: str) -> str:
        """Build normalized cache key for Lingua phrase-level detection."""
        normalized = re.sub(r"\s+", " ", (phrase or "").strip().lower())
        return "L:" + normalized[:200]

    @staticmethod
    def _build_fallback_cache_key(phrase: str) -> str:
        """Build normalized cache key for fallback whole-phrase detection."""
        normalized = re.sub(r"\s+", " ", (phrase or "").strip().lower())
        return "F:" + normalized[:200]

    # ═════════════════════════════════════════════════════════════════════════
    # Lingua engine
    # ═════════════════════════════════════════════════════════════════════════

    def _lingua_segments(self, phrase: str) -> Tuple[List[Dict[str, Any]], bool]:
        """
        Use lingua to get language spans, then post-filter loanword-only EN spans.

        Returns (segments, used_fallback).
        """
        cache_key = self._build_lingua_cache_key(phrase)
        if cache_key in self._detection_cache:
            return self._detection_cache[cache_key], False

        # Fast path: pure Cyrillic — skip lingua call
        if not self.LATIN_PATTERN.search(phrase):
            result: List[Dict[str, Any]] = [
                {"text": phrase, "language": "ru-RU", "confidence": 0.95}
            ]
            self._detection_cache[cache_key] = result
            return result, False

        has_cyrillic = bool(self.CYRILLIC_PATTERN.search(phrase))

        # Pure Latin phrase: use detect_language_of (more reliable for short texts)
        if not has_cyrillic:
            result = self._lingua_pure_latin(phrase)
            self._detection_cache[cache_key] = result
            return result, False

        # Mixed phrase: fast-path if all Latin words are loanwords
        latin_words = set(re.findall(r"\b[A-Za-z]+\b", phrase.lower()))
        if latin_words and latin_words.issubset(self.LOANWORDS):
            result = [{"text": phrase, "language": "ru-RU", "confidence": 0.85}]
            self._detection_cache[cache_key] = result
            return result, False

        # Use detect_multiple_languages_of for intra-sentence boundary detection
        try:
            spans = _LINGUA_DETECTOR.detect_multiple_languages_of(phrase)
        except Exception as exc:
            logger.debug(f"lingua error on phrase '{phrase[:40]}': {exc}")
            lang, conf = self._detect_fallback(phrase)
            return self._build_single_segment(phrase, lang, conf), True

        if not spans:
            lang, conf = self._detect_fallback(phrase)
            return self._build_single_segment(phrase, lang, conf), True

        # Convert lingua spans → segments with loanword post-filtering
        result = []
        for span in spans:
            span_text = phrase[span.start_index : span.end_index]
            if not span_text.strip():
                continue
            if span.language == Language.ENGLISH:
                # Strip Cyrillic words that lingua incorrectly merged into EN span
                # e.g. "Метод stochastic gradient" → peel off "Метод " as RU
                ru_prefix, en_core, ru_suffix = self._peel_cyrillic_edges(span_text)
                if ru_prefix:
                    result.append({"text": ru_prefix, "language": "ru-RU", "confidence": 0.82})
                if en_core and self._is_real_english(en_core):
                    result.append({"text": en_core, "language": "en-US", "confidence": 0.92})
                elif en_core:
                    result.append({"text": en_core, "language": "ru-RU", "confidence": 0.78})
                if ru_suffix:
                    result.append({"text": ru_suffix, "language": "ru-RU", "confidence": 0.82})
            else:
                result.extend(self._split_short_english_markers_in_ru_text(span_text.strip()))

        if not result:
            result = self._build_single_segment(phrase, "ru-RU", 0.70)
        self._detection_cache[cache_key] = result
        return result, False

    def _lingua_pure_latin(self, phrase: str) -> List[Dict[str, Any]]:
        """
        Detect language for a phrase with NO Cyrillic.

        Uses detect_language_of (single result) — more reliable for short texts
        like "Hello" or "machine learning". Loanword-only phrases kept as Russian.
        """
        words_lower = [w.lower() for w in re.findall(r"\b[A-Za-z]+\b", phrase)]
        if words_lower and all(w in self.LOANWORDS for w in words_lower):
            return [{"text": phrase, "language": "ru-RU", "confidence": 0.80}]

        try:
            detected = _LINGUA_DETECTOR.detect_language_of(phrase)
            if detected is None:
                lang, conf = self._detect_with_regex(phrase)
                return self._build_single_segment(phrase, lang, conf)
            lang = "en-US" if detected == Language.ENGLISH else "ru-RU"
            return self._build_single_segment(phrase, lang, 0.92)
        except Exception as exc:
            logger.debug(f"lingua pure-latin error '{phrase[:40]}': {exc}")
            lang, conf = self._detect_with_regex(phrase)
            return self._build_single_segment(phrase, lang, conf)

    @staticmethod
    def _peel_cyrillic_edges(text: str) -> Tuple[str, str, str]:
        """
        Split a lingua-detected EN span into (ru_prefix, en_core, ru_suffix).

        lingua sometimes includes adjacent Cyrillic words in an EN span:
          "Метод stochastic gradient descent" → ("Метод", "stochastic gradient descent", "")
          "attention mechanism для" → ("", "attention mechanism", "для")

        Returns stripped strings; empty string means no prefix/suffix.
        """
        # Tokenise into word-level tokens preserving spaces
        tokens = re.findall(r"[А-Яа-яЁё]+|[A-Za-z][A-Za-z'\-]*|[^\w]+|\d+", text)
        if not tokens:
            return "", text.strip(), ""

        def is_cyrillic_word(t: str) -> bool:
            return bool(re.fullmatch(r"[А-Яа-яЁё]+", t))

        def is_whitespace(t: str) -> bool:
            return t.strip() == ""

        # Strip Cyrillic words from the left
        left_cut = 0
        for i, tok in enumerate(tokens):
            if is_cyrillic_word(tok):
                left_cut = i + 1
            elif not is_whitespace(tok):
                break

        # Strip Cyrillic words from the right
        right_cut = len(tokens)
        for i in range(len(tokens) - 1, -1, -1):
            if is_cyrillic_word(tokens[i]):
                right_cut = i
            elif not is_whitespace(tokens[i]):
                break

        prefix = "".join(tokens[:left_cut]).strip()
        core = "".join(tokens[left_cut:right_cut]).strip()
        suffix = "".join(tokens[right_cut:]).strip()
        return prefix, core, suffix

    def _is_real_english(self, text: str) -> bool:
        """
        Return True when an EN span should actually trigger the EN voice.

        Filters out loanword-only spans like "API", "ok wifi", "CPU GPU".
        """
        words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text)
        if not words:
            return False

        words_lower = [w.lower() for w in words]

        # English function words → definitely real English
        if set(words_lower) & self.ENGLISH_INDICATORS:
            return True

        non_loanwords = [w for w in words_lower if w not in self.LOANWORDS]
        if not non_loanwords:
            return False  # All loanwords → keep Russian

        # In mixed RU sentence, a single isolated EN term is usually pronounced
        # in Russian context (e.g. "backpropagation" in technical lecture).
        # Switch to EN voice only for richer clusters or explicit EN indicators.
        if len(non_loanwords) == 1:
            normalized_single = re.sub(r"[^a-z]", "", non_loanwords[0].lower())
            if normalized_single in self.ENGLISH_SHORT_STANDALONE:
                return True
            return False

        letters_only = re.sub(r"[^A-Za-z]", "", text)

        # Long enough cluster with real EN words
        if len(letters_only) >= self._min_en_cluster_chars:
            return True

        # Enough substantial non-loanword EN words
        substantial = [w for w in non_loanwords if len(w) >= 3]
        return len(substantial) >= self._min_en_cluster_words

    def _split_short_english_markers_in_ru_text(
        self,
        text: str,
        ru_confidence: float = 0.90,
        en_confidence: float = 0.88,
    ) -> List[Dict[str, Any]]:
        """Split RU span when it contains standalone short EN markers."""
        marker_pattern = re.compile(r"\b[A-Za-z][A-Za-z'\-]*\b")
        en_tail_pattern = re.compile(r"(?:[\s,;:!?\"'«»“”()\[\]{}-]+[A-Za-z][A-Za-z'\-]*){0,3}")
        trailing_punct_pattern = re.compile(r'[\]\)\}"\'»”.,!?;:…-]*')
        parts: List[Dict[str, Any]] = []
        cursor = 0

        for match in marker_pattern.finditer(text):
            token = match.group(0)
            normalized = re.sub(r"[^a-z]", "", token.lower())
            if normalized not in self.ENGLISH_SHORT_STANDALONE:
                continue

            ru_chunk = text[cursor : match.start()]
            if ru_chunk.strip():
                parts.append(
                    {"text": ru_chunk.strip(), "language": "ru-RU", "confidence": ru_confidence}
                )

            en_tail_match = en_tail_pattern.match(text[match.end() :])
            en_tail = en_tail_match.group(0) if en_tail_match else ""
            en_chunk_end = match.end() + len(en_tail)
            en_chunk_text = text[match.start() : en_chunk_end]

            punctuation_match = trailing_punct_pattern.match(text[en_chunk_end:])
            trailing = punctuation_match.group(0) if punctuation_match else ""
            parts.append(
                {
                    "text": f"{en_chunk_text}{trailing}".strip(),
                    "language": "en-US",
                    "confidence": en_confidence,
                }
            )
            cursor = en_chunk_end + len(trailing)

        tail = text[cursor:]
        if tail.strip():
            parts.append({"text": tail.strip(), "language": "ru-RU", "confidence": ru_confidence})

        return parts or self._build_single_segment(text.strip(), "ru-RU", ru_confidence)

    # ═════════════════════════════════════════════════════════════════════════
    # Fallback detection (langdetect → regex)
    # ═════════════════════════════════════════════════════════════════════════

    def _detect_fallback(self, phrase: str) -> Tuple[str, float]:
        """Whole-phrase detection when lingua is unavailable."""
        cache_key = self._build_fallback_cache_key(phrase)
        if cache_key in self._detection_cache:
            return self._detection_cache[cache_key]

        if LANGDETECT_AVAILABLE:
            result = self._detect_with_langdetect(phrase)
        else:
            result = self._detect_with_regex(phrase)

        self._detection_cache[cache_key] = result
        return result

    def _detect_with_langdetect(self, phrase: str) -> Tuple[str, float]:
        cyrillic_count = len(self.CYRILLIC_PATTERN.findall(phrase))
        latin_count = len(self.LATIN_PATTERN.findall(phrase))
        total = cyrillic_count + latin_count

        if total == 0:
            return "ru-RU", 0.3
        if latin_count == 0:
            return "ru-RU", 0.95

        words_lower = set(re.findall(r"\b\w+\b", phrase.lower()))
        if words_lower and words_lower.issubset(self.LOANWORDS):
            return "ru-RU", 0.80

        try:
            detections = detect_langs(phrase)  # type: ignore[name-defined]
            if not detections:
                return self._detect_with_regex(phrase)
            top = detections[0]
            lang_map = {"ru": "ru-RU", "en": "en-US"}
            if top.lang not in lang_map:
                return self._detect_with_regex(phrase)
            mapped = lang_map[top.lang]
            conf = float(top.prob)
            if (
                mapped == "en-US"
                and cyrillic_count / total > settings.mixed_cyrillic_skeptic_threshold
            ):
                return "ru-RU", 0.70
            return mapped, min(0.95, conf)
        except Exception:
            return self._detect_with_regex(phrase)

    def _detect_with_regex(self, phrase: str) -> Tuple[str, float]:
        cyrillic_count = len(self.CYRILLIC_PATTERN.findall(phrase))
        latin_count = len(self.LATIN_PATTERN.findall(phrase))
        total = cyrillic_count + latin_count

        if total == 0:
            return "ru-RU", 0.3

        cyrillic_ratio = cyrillic_count / total
        latin_ratio = latin_count / total
        words_lower = set(re.findall(r"\b\w+\b", phrase.lower()))
        has_indicators = bool(words_lower & self.ENGLISH_INDICATORS)

        if cyrillic_count == 0:
            if words_lower and words_lower.issubset(self.LOANWORDS) and not has_indicators:
                return "ru-RU", 0.70
            return "en-US", 0.90 if has_indicators else 0.75

        if latin_count == 0:
            return "ru-RU", min(0.95, 0.6 + cyrillic_ratio / 2.5)

        if cyrillic_ratio > settings.mixed_dominance_threshold:
            return "ru-RU", min(0.95, 0.6 + cyrillic_ratio / 2.5)

        if latin_ratio > settings.mixed_dominance_threshold:
            return (
                ("en-US", min(0.95, 0.6 + latin_ratio / 2.5)) if has_indicators else ("ru-RU", 0.65)
            )

        return ("en-US", 0.70) if has_indicators else ("ru-RU", 0.60)

    # ═════════════════════════════════════════════════════════════════════════
    # Utilities
    # ═════════════════════════════════════════════════════════════════════════

    def _append_or_merge(
        self,
        segments: List[Dict[str, Any]],
        text: str,
        language: str,
        confidence: float,
    ) -> None:
        text = (text or "").strip()
        if not text:
            return
        if segments and segments[-1]["language"] == language:
            prev = segments[-1]["text"]
            joiner = (
                ""
                if (
                    prev.endswith(("(", "[", "«", '"'))
                    or text.startswith((")", "]", ".", ",", ";", ":", "!", "?", "…"))
                )
                else " "
            )
            segments[-1]["text"] = f"{prev}{joiner}{text}".strip()
            segments[-1]["confidence"] = (segments[-1]["confidence"] + confidence) / 2
        else:
            segments.append({"text": text, "language": language, "confidence": confidence})

    def _split_into_phrases(self, text: str) -> List[str]:
        """Split text at sentence boundaries, protecting abbreviations/quotes."""
        protected = text
        placeholder_map: Dict[str, str] = {}
        idx = 0

        def protect(pattern: re.Pattern, src: str) -> str:
            nonlocal idx

            def repl(m: re.Match) -> str:
                nonlocal idx
                key = f"__P{idx}__"
                idx += 1
                placeholder_map[key] = m.group(0)
                return key

            return pattern.sub(repl, src)

        protected = protect(self.QUOTED_GROUP_PATTERN, protected)
        protected = protect(self.MULTI_DOT_ABBREVIATION_PATTERN, protected)
        protected = protect(self.ABBREVIATION_PATTERN, protected)
        protected = protect(self.MATH_EXPR_PATTERN, protected)

        parts = self.SENTENCE_SPLIT.split(protected)
        phrases = []
        for part in parts:
            part = part.strip()
            if part:
                for key, original in placeholder_map.items():
                    part = part.replace(key, original)
                phrases.append(part)

        return phrases if phrases else [text]

    # ── Kept for backward-compat (synthesis.py uses _detect_phrase_language) ──
    def _detect_phrase_language(self, phrase: str) -> Tuple[str, float]:
        if LINGUA_AVAILABLE:
            segs, _ = self._lingua_segments(phrase)
            # Return dominant language
            ru = sum(len(s["text"]) for s in segs if s["language"] == "ru-RU")
            en = sum(len(s["text"]) for s in segs if s["language"] == "en-US")
            lang = "ru-RU" if ru >= en else "en-US"
            conf = max((s["confidence"] for s in segs if s["language"] == lang), default=0.7)
            return lang, conf
        return self._detect_fallback(phrase)

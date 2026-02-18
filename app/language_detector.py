"""
Language detection for mixed Russian/English text.
Professional implementation using Google's langdetect library with smart filtering.
"""

import re
from typing import List, Dict, Any, Tuple

from loguru import logger
from cachetools import TTLCache

from .settings import settings

try:
    from langdetect import detect_langs, DetectorFactory, LangDetectException

    # Set seed for consistent results
    DetectorFactory.seed = 0
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False
    logger.warning("langdetect not available, falling back to regex-based detection")


class LanguageDetector:
    """
    Professional language detector combining Google's langdetect with smart filtering.

    Strategy:
    - Use langdetect (Google quality) for primary detection
    - Filter out loanwords and technical terms
    - Context-aware segment merging for natural speech
    - Fallback to regex-based detection if langdetect unavailable
    """

    # Common loanwords and technical terms used in Russian speech
    # These should NOT trigger language switch
    LOANWORDS: frozenset = frozenset(
        {
            # Tech terms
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
            # Common abbreviations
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
            # Other
            "covid",
            "zoom",
            "skype",
            "telegram",
            "whatsapp",
        }
    )

    # Pure English function words that indicate true English text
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
            "it",
            "we",
            "they",
            "my",
            "your",
            "his",
            "her",
        }
    )

    # Compiled patterns for better performance
    CYRILLIC_PATTERN = re.compile(r"[а-яёА-ЯЁ]")
    LATIN_PATTERN = re.compile(r"[a-zA-Z]")
    # Split by sentence boundaries or long pauses
    SENTENCE_SPLIT = re.compile(r"[.!?]+\s+|[.!?]+$|[\n]{2,}")
    # Common abbreviations that should not trigger sentence boundary splits
    ABBREVIATION_PATTERN = re.compile(
        r"\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|vs|etc|e\.g|i\.e|т\.д|т\.п|г|ул|рис|см)\."
    )
    MULTI_DOT_ABBREVIATION_PATTERN = re.compile(r"\b(?:[A-Za-zА-Яа-яЁё]\.){2,}")
    MATH_EXPR_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\s*[+\-*/=]\s*\d+(?:[.,]\d+)?\b")
    QUOTED_GROUP_PATTERN = re.compile(r'[«"“][^»”"]+[»”"]')

    # Detection cache: 1000 most recent phrases, 1 hour TTL
    # Speeds up repeated detections (e.g., common greetings, UI text)
    _detection_cache = TTLCache(
        maxsize=settings.mixed_langdetect_cache_size,
        ttl=settings.mixed_langdetect_cache_ttl,
    )

    def __init__(self):
        """Initialize language detector."""
        self.use_langdetect = LANGDETECT_AVAILABLE
        self._last_quality_metrics: Dict[str, Any] = {
            "language_switches": 0,
            "fallback_detection_ratio": 0.0,
            "average_segment_length": 0.0,
            "segments_count": 0,
            "phrases_count": 0,
        }
        if self.use_langdetect:
            logger.info("Using langdetect (Google's language detector) with TTL cache")
        else:
            logger.warning(
                "Using fallback regex-based detection (install langdetect for better accuracy)"
            )

    def detect_segments(self, text: str) -> List[Dict[str, Any]]:
        """
        Detect language segments in mixed text using phrase-level analysis.

        Strategy:
        1. Split text into phrases (by punctuation/newlines)
        2. Determine dominant language for each phrase
        3. Merge adjacent same-language phrases
        4. Return minimal segments for natural speech

        Args:
            text: Input text with potentially mixed languages

        Returns:
            List of segment dictionaries with 'text', 'language', and 'confidence' keys
        """
        if not text or not text.strip():
            return []

        # Split into phrases for analysis
        phrases = self._split_into_phrases(text)

        if not phrases:
            return []

        # Detect language for each phrase
        segments: List[Dict[str, Any]] = []

        fallback_count = 0
        phrase_count = 0

        for phrase_text in phrases:
            if not phrase_text.strip():
                continue

            language, confidence, used_fallback = self._detect_phrase_language_with_meta(
                phrase_text
            )
            phrase_count += 1
            fallback_count += int(used_fallback)

            # Merge with previous segment if same language
            if segments and segments[-1]["language"] == language:
                segments[-1]["text"] += " " + phrase_text.strip()
                # Update confidence to average
                segments[-1]["confidence"] = (segments[-1]["confidence"] + confidence) / 2
            else:
                segments.append(
                    {"text": phrase_text.strip(), "language": language, "confidence": confidence}
                )

        if len(segments) > 1:
            logger.debug(f"Detected {len(segments)} language segments")

        switch_count = sum(
            1
            for i in range(1, len(segments))
            if segments[i]["language"] != segments[i - 1]["language"]
        )
        avg_segment_length = (
            sum(len(segment["text"]) for segment in segments) / len(segments)
            if segments
            else 0.0
        )
        fallback_ratio = (fallback_count / phrase_count) if phrase_count else 0.0

        self._last_quality_metrics = {
            "language_switches": switch_count,
            "fallback_detection_ratio": round(fallback_ratio, 3),
            "average_segment_length": round(avg_segment_length, 2),
            "segments_count": len(segments),
            "phrases_count": phrase_count,
        }

        return segments

    def get_last_quality_metrics(self) -> Dict[str, Any]:
        """Get mixed-quality metrics for the latest detection run."""
        return dict(self._last_quality_metrics)

    def _split_into_phrases(self, text: str) -> List[str]:
        """
        Split text into phrases for language analysis.

        Splits on:
        - Sentence endings (. ! ?)
        - Paragraph breaks (double newlines)
        - Keep punctuation with phrases

        Args:
            text: Input text

        Returns:
            List of phrase strings
        """
        protected_text = text
        placeholder_map: Dict[str, str] = {}
        placeholder_idx = 0

        def _protect(pattern: re.Pattern, source: str) -> str:
            nonlocal placeholder_idx

            def repl(match: re.Match) -> str:
                nonlocal placeholder_idx
                key = f"__LDP_{placeholder_idx}__"
                placeholder_idx += 1
                placeholder_map[key] = match.group(0)
                return key

            return pattern.sub(repl, source)

        # Protect constructs where punctuation must stay inside a single phrase
        protected_text = _protect(self.QUOTED_GROUP_PATTERN, protected_text)
        protected_text = _protect(self.MULTI_DOT_ABBREVIATION_PATTERN, protected_text)
        protected_text = _protect(self.ABBREVIATION_PATTERN, protected_text)
        protected_text = _protect(self.MATH_EXPR_PATTERN, protected_text)

        # Split but keep semantic boundaries outside protected spans
        parts = self.SENTENCE_SPLIT.split(protected_text)

        phrases = []
        for part in parts:
            part = part.strip()
            if part:
                for key, original in placeholder_map.items():
                    if key in part:
                        part = part.replace(key, original)
                phrases.append(part)

        # If no splits found, return whole text
        if not phrases:
            return [text]

        return phrases

    def _detect_phrase_language(self, phrase: str) -> Tuple[str, float]:
        """Compatibility wrapper returning language + confidence."""
        language, confidence, _used_fallback = self._detect_phrase_language_with_meta(phrase)
        return language, confidence

    def _detect_phrase_language_with_meta(self, phrase: str) -> Tuple[str, float, bool]:
        """
        Detect language of a phrase using langdetect or fallback to regex.

        Uses TTL cache to speed up repeated detections of common phrases.

        Strategy with langdetect (Swiss precision):
        1. Use langdetect for primary detection with confidence scores
        2. Filter loanwords - if phrase only contains loanwords, treat as Russian
        3. Check for strong language indicators
        4. Smart fallback to Cyrillic ratio if detection uncertain

        Fallback strategy (regex-based):
        - Character ratio analysis
        - Loanword filtering
        - English indicator detection

        Args:
            phrase: Text phrase to analyze

        Returns:
            Tuple of (language_code, confidence)
            where confidence is 0.0-1.0
        """
        # Check cache first (TTL: 1 hour)
        cache_key = phrase.strip().lower()[:200]  # Limit key size
        if cache_key in self._detection_cache:
            result = self._detection_cache[cache_key]
            logger.debug(f"Cache hit for phrase detection (len={len(phrase)})")
            return result[0], result[1], False

        # Perform detection
        if self.use_langdetect:
            result, used_fallback = self._detect_with_langdetect_with_meta(phrase)
        else:
            result = self._detect_with_regex(phrase)
            used_fallback = True

        # Store in cache
        self._detection_cache[cache_key] = result

        return result[0], result[1], used_fallback

    def _detect_with_langdetect_with_meta(self, phrase: str) -> Tuple[Tuple[str, float], bool]:
        """Detect with langdetect and indicate if regex fallback was used."""
        # Quick checks first
        cyrillic_count = len(self.CYRILLIC_PATTERN.findall(phrase))
        latin_count = len(self.LATIN_PATTERN.findall(phrase))
        total_letters = cyrillic_count + latin_count

        if total_letters == 0:
            return ("ru-RU", 0.3), False

        # Pure Cyrillic - definitely Russian
        if latin_count == 0 and cyrillic_count > 0:
            return ("ru-RU", 0.95), False

        # Check for loanwords - if only loanwords, treat as Russian context
        words_lower = set(re.findall(r"\b\w+\b", phrase.lower()))
        has_english_indicators = bool(words_lower & self.ENGLISH_INDICATORS)

        if latin_count > 0 and words_lower and words_lower.issubset(self.LOANWORDS):
            return ("ru-RU", 0.8), False

        try:
            detections = detect_langs(phrase)
            if not detections:
                return self._detect_with_regex(phrase), True

            top_detection = detections[0]
            detected_lang = top_detection.lang
            confidence = top_detection.prob

            lang_map = {"ru": "ru-RU", "en": "en-US"}
            if detected_lang not in lang_map:
                return self._detect_with_regex(phrase), True

            mapped_lang = lang_map[detected_lang]

            if mapped_lang == "en-US" and has_english_indicators:
                confidence = min(0.95, confidence + 0.15)

            if (
                mapped_lang == "en-US"
                and cyrillic_count / total_letters > settings.mixed_cyrillic_skeptic_threshold
            ):
                return ("ru-RU", 0.7), False

            if mapped_lang == "ru-RU" and cyrillic_count > 0:
                confidence = min(0.95, confidence + 0.1)

            return (mapped_lang, float(confidence)), False
        except (LangDetectException, Exception) as e:
            logger.debug(f"langdetect failed for phrase '{phrase[:50]}...': {e}")
            return self._detect_with_regex(phrase), True

    def _detect_with_langdetect(self, phrase: str) -> Tuple[str, float]:
        """
        Swiss-precision detection using Google's langdetect.

        Returns:
            Tuple of (language_code, confidence)
        """
        result, _used_fallback = self._detect_with_langdetect_with_meta(phrase)
        return result

    def _detect_with_regex(self, phrase: str) -> Tuple[str, float]:
        """
        Detect language of a phrase using character ratio and word analysis.

        Logic:
        - If 100% Latin (no Cyrillic) -> English (unless only loanwords)
        - If >70% Cyrillic -> Russian (even with loanwords)
        - If mixed -> check for English indicators
        - Balanced ratio -> use word analysis

        Args:
            phrase: Text phrase to analyze

        Returns:
            Tuple of (language_code, confidence)
            where confidence is 0.0-1.0
        """
        # Count character types
        cyrillic_count = len(self.CYRILLIC_PATTERN.findall(phrase))
        latin_count = len(self.LATIN_PATTERN.findall(phrase))
        total_letters = cyrillic_count + latin_count

        if total_letters == 0:
            # No letters (numbers, punctuation only)
            return "ru-RU", 0.3

        # Calculate ratios
        cyrillic_ratio = cyrillic_count / total_letters if total_letters > 0 else 0
        latin_ratio = latin_count / total_letters if total_letters > 0 else 0

        # Extract words for analysis
        words_lower = set(re.findall(r"\b\w+\b", phrase.lower()))
        has_english_indicators = bool(words_lower & self.ENGLISH_INDICATORS)

        # CASE 1: Pure Latin (no Cyrillic at all)
        if cyrillic_count == 0 and latin_count > 0:
            # Check if it's only loanwords used in Russian context
            if words_lower and words_lower.issubset(self.LOANWORDS) and not has_english_indicators:
                # Only loanwords -> probably Russian context
                return "ru-RU", 0.7
            else:
                # Real English text
                confidence = 0.9 if has_english_indicators else 0.75
                return "en-US", confidence

        # CASE 2: Pure Cyrillic (no Latin at all)
        if latin_count == 0 and cyrillic_count > 0:
            confidence = min(0.95, 0.6 + cyrillic_ratio / 2.5)
            return "ru-RU", confidence

        # CASE 3: Mixed content - determine by dominance
        # Strong Cyrillic presence (>70%) -> Russian even with loanwords
        if cyrillic_ratio > settings.mixed_dominance_threshold:
            confidence = min(0.95, 0.6 + cyrillic_ratio / 2.5)
            return "ru-RU", confidence

        # Strong Latin presence (>70%) -> check if really English
        if latin_ratio > settings.mixed_dominance_threshold:
            if has_english_indicators:
                # True English text with function words
                confidence = min(0.95, 0.6 + latin_ratio / 2.5)
                return "en-US", confidence
            else:
                # Probably Russian with transliteration or many loanwords
                return "ru-RU", 0.65

        # CASE 4: Balanced mix (30-70% each)
        # Use English indicators as deciding factor
        if has_english_indicators:
            return "en-US", 0.7

        # Slight Cyrillic advantage -> Russian
        if cyrillic_count >= latin_count:
            return "ru-RU", 0.6
        else:
            # Slight Latin advantage but no indicators -> likely Russian with loanwords
            return "ru-RU", 0.55

    def clear_cache(self) -> None:
        """Clear detection cache."""
        self._detection_cache.clear()
        logger.debug("Language detector cache cleared")

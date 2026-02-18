"""
Language detection for mixed Russian/English text.
Professional implementation using Google's langdetect library with smart filtering.
"""

import re
from typing import List, Dict, Any, Tuple

from loguru import logger
from cachetools import TTLCache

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

    # Detection cache: 1000 most recent phrases, 1 hour TTL
    # Speeds up repeated detections (e.g., common greetings, UI text)
    _detection_cache = TTLCache(maxsize=1000, ttl=3600)

    def __init__(self):
        """Initialize language detector."""
        self.use_langdetect = LANGDETECT_AVAILABLE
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

        for phrase_text in phrases:
            if not phrase_text.strip():
                continue

            language, confidence = self._detect_phrase_language(phrase_text)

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

        return segments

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
        # Split but keep delimiters
        parts = self.SENTENCE_SPLIT.split(text)

        phrases = []
        for part in parts:
            part = part.strip()
            if part:
                phrases.append(part)

        # If no splits found, return whole text
        if not phrases:
            return [text]

        return phrases

    def _detect_phrase_language(self, phrase: str) -> Tuple[str, float]:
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
            return result

        # Perform detection
        if self.use_langdetect:
            result = self._detect_with_langdetect(phrase)
        else:
            result = self._detect_with_regex(phrase)

        # Store in cache
        self._detection_cache[cache_key] = result

        return result

    def _detect_with_langdetect(self, phrase: str) -> Tuple[str, float]:
        """
        Swiss-precision detection using Google's langdetect.

        Returns:
            Tuple of (language_code, confidence)
        """
        # Quick checks first
        cyrillic_count = len(self.CYRILLIC_PATTERN.findall(phrase))
        latin_count = len(self.LATIN_PATTERN.findall(phrase))
        total_letters = cyrillic_count + latin_count

        if total_letters == 0:
            return "ru-RU", 0.3

        # Pure Cyrillic - definitely Russian
        if latin_count == 0 and cyrillic_count > 0:
            return "ru-RU", 0.95

        # Check for loanwords - if only loanwords, treat as Russian context
        words_lower = set(re.findall(r"\b\w+\b", phrase.lower()))
        has_english_indicators = bool(words_lower & self.ENGLISH_INDICATORS)

        if latin_count > 0 and words_lower and words_lower.issubset(self.LOANWORDS):
            # Only technical terms/loanwords - keep in Russian context
            return "ru-RU", 0.8

        # Use langdetect for smart detection
        try:
            # detect_langs returns list of DetectedLanguage objects with .lang and .prob
            detections = detect_langs(phrase)

            if not detections:
                # Fallback to regex
                return self._detect_with_regex(phrase)

            # Get top detection
            top_detection = detections[0]
            detected_lang = top_detection.lang
            confidence = top_detection.prob

            # Map langdetect codes to our format
            lang_map = {
                "ru": "ru-RU",
                "en": "en-US",
            }

            if detected_lang not in lang_map:
                # Unknown/short-text language: fallback to regex for stability
                return self._detect_with_regex(phrase)

            mapped_lang = lang_map[detected_lang]

            # Boost confidence if we have strong indicators
            if mapped_lang == "en-US" and has_english_indicators:
                confidence = min(0.95, confidence + 0.15)

            # If detected as English but high Cyrillic ratio, be skeptical
            if mapped_lang == "en-US" and cyrillic_count / total_letters > 0.3:
                # Probably Russian with transliteration
                return "ru-RU", 0.7

            # If detected as Russian with some Latin but no English indicators
            # and decent Cyrillic - trust it
            if mapped_lang == "ru-RU" and cyrillic_count > 0:
                confidence = min(0.95, confidence + 0.1)

            return mapped_lang, float(confidence)

        except (LangDetectException, Exception) as e:
            # Fallback to regex on any error
            logger.debug(f"langdetect failed for phrase '{phrase[:50]}...': {e}")
            return self._detect_with_regex(phrase)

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
        if cyrillic_ratio > 0.7:
            confidence = min(0.95, 0.6 + cyrillic_ratio / 2.5)
            return "ru-RU", confidence

        # Strong Latin presence (>70%) -> check if really English
        if latin_ratio > 0.7:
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
        """Clear cache (kept for API compatibility)."""
        # Cache removed in simplified version
        logger.debug("Language detector cache cleared (no cache in current implementation)")

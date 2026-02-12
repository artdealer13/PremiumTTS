"""
Language detection for mixed Russian/English text.
Simplified and improved version with smarter context-aware detection.
"""
import re
import logging
from typing import List, Dict, Any, Tuple

logger = logging.getLogger(__name__)


class LanguageDetector:
    """
    Detects language segments in mixed Russian/English text.
    
    Strategy:
    - Analyze text at sentence/phrase level, not word level
    - Use character ratio to determine dominant language
    - Treat technical terms and loanwords as part of the dominant language
    - Avoid excessive language switching for natural speech
    """
    
    # Common loanwords and technical terms used in Russian speech
    # These should NOT trigger language switch
    LOANWORDS: frozenset = frozenset({
        # Tech terms
        'api', 'app', 'web', 'email', 'login', 'online', 'offline', 'wifi', 'bluetooth',
        'iphone', 'android', 'windows', 'mac', 'ios', 'google', 'youtube',
        'pdf', 'jpeg', 'mp3', 'html', 'css', 'javascript', 'python', 'github',
        # Common abbreviations  
        'ok', 'okay', 'it', 'ai', 'ml', 'pc', 'usb', 'ssd', 'ram', 'cpu', 'gpu',
        'ceo', 'hr', 'pr', 'qa', 'ux', 'ui', 'seo', 'crm', 'vpn',
        # Other
        'covid', 'zoom', 'skype', 'telegram', 'whatsapp',
    })
    
    # Pure English function words that indicate true English text
    ENGLISH_INDICATORS: frozenset = frozenset({
        'the', 'is', 'are', 'was', 'were', 'have', 'has', 'had', 'will', 'would',
        'this', 'that', 'these', 'those', 'which', 'what', 'where', 'when', 'how',
        'i', 'you', 'he', 'she', 'it', 'we', 'they', 'my', 'your', 'his', 'her',
    })
    
    # Compiled patterns for better performance
    CYRILLIC_PATTERN = re.compile(r'[а-яёА-ЯЁ]')
    LATIN_PATTERN = re.compile(r'[a-zA-Z]')
    # Split by sentence boundaries or long pauses
    SENTENCE_SPLIT = re.compile(r'[.!?]+\s+|[.!?]+$|[\n]{2,}')
    
    def __init__(self):
        """Initialize language detector."""
        pass
    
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
            if segments and segments[-1]['language'] == language:
                segments[-1]['text'] += ' ' + phrase_text.strip()
                # Update confidence to average
                segments[-1]['confidence'] = (segments[-1]['confidence'] + confidence) / 2
            else:
                segments.append({
                    'text': phrase_text.strip(),
                    'language': language,
                    'confidence': confidence
                })
        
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
            return 'ru-RU', 0.3
        
        # Calculate ratios
        cyrillic_ratio = cyrillic_count / total_letters if total_letters > 0 else 0
        latin_ratio = latin_count / total_letters if total_letters > 0 else 0
        
        # Extract words for analysis
        words_lower = set(re.findall(r'\b\w+\b', phrase.lower()))
        has_english_indicators = bool(words_lower & self.ENGLISH_INDICATORS)
        
        # CASE 1: Pure Latin (no Cyrillic at all)
        if cyrillic_count == 0 and latin_count > 0:
            # Check if it's only loanwords used in Russian context
            if words_lower and words_lower.issubset(self.LOANWORDS) and not has_english_indicators:
                # Only loanwords -> probably Russian context
                return 'ru-RU', 0.7
            else:
                # Real English text
                confidence = 0.9 if has_english_indicators else 0.75
                return 'en-US', confidence
        
        # CASE 2: Pure Cyrillic (no Latin at all)
        if latin_count == 0 and cyrillic_count > 0:
            confidence = min(0.95, 0.6 + cyrillic_ratio / 2.5)
            return 'ru-RU', confidence
        
        # CASE 3: Mixed content - determine by dominance
        # Strong Cyrillic presence (>70%) -> Russian even with loanwords
        if cyrillic_ratio > 0.7:
            confidence = min(0.95, 0.6 + cyrillic_ratio / 2.5)
            return 'ru-RU', confidence
        
        # Strong Latin presence (>70%) -> check if really English
        if latin_ratio > 0.7:
            if has_english_indicators:
                # True English text with function words
                confidence = min(0.95, 0.6 + latin_ratio / 2.5)
                return 'en-US', confidence
            else:
                # Probably Russian with transliteration or many loanwords
                return 'ru-RU', 0.65
        
        # CASE 4: Balanced mix (30-70% each)
        # Use English indicators as deciding factor
        if has_english_indicators:
            return 'en-US', 0.7
        
        # Slight Cyrillic advantage -> Russian
        if cyrillic_count >= latin_count:
            return 'ru-RU', 0.6
        else:
            # Slight Latin advantage but no indicators -> likely Russian with loanwords
            return 'ru-RU', 0.55
    
    def clear_cache(self) -> None:
        """Clear cache (kept for API compatibility)."""
        # Cache removed in simplified version
        logger.debug("Language detector cache cleared (no cache in current implementation)")

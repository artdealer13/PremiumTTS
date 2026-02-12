"""
Language detection for mixed Russian/English text.
Improved version with caching and better performance.
"""
import re
import logging
from functools import lru_cache
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)


class LanguageDetector:
    """
    Detects language segments in mixed Russian/English text.
    
    Features:
    - Robust detection using character analysis and common word lists
    - Caching for repeated word detection
    - Smart segment merging to avoid excessive language switching
    """
    
    # Common English words and frequent loanwords for robust detection
    COMMON_ENGLISH_WORDS: frozenset = frozenset({
        'my', 'is', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'from', 'as',
        'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'can', 'must',
        'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'am', 'are', 'was', 'were',
        'not', 'no', 'yes', 'so', 'if', 'all', 'any', 'each', 'every', 'both', 'some', 'such', 'than', 'too', 'very',
        'when', 'what', 'who', 'which', 'where', 'why', 'how', 'here', 'there', 'then', 'now', 'just', 'also', 'only',
        'get', 'got', 'make', 'made', 'take', 'took', 'come', 'came', 'see', 'saw', 'know', 'knew', 'think', 'thought',
        'want', 'need', 'like', 'love', 'work', 'play', 'go', 'went', 'say', 'said', 'tell', 'told', 'find', 'found',
        'new', 'old', 'good', 'great', 'high', 'small', 'large', 'long', 'big', 'right', 'real', 'best', 'first', 'last',
        'day', 'way', 'time', 'year', 'thing', 'life', 'world', 'man', 'people', 'child', 'part', 'number', 'fact',
        'hello', 'hi', 'ok', 'okay', 'hey', 'thanks', 'please', 'sorry', 'yes', 'yeah', 'no', 'well',
        'english', 'language', 'text', 'file', 'code', 'app', 'web', 'online', 'download', 'login', 'email', 'link',
        'team', 'project', 'data', 'api', 'ai', 'ml', 'it', 'pc', 'ceo', 'hr', 'qa', 'ux', 'ui',
    })
    
    # Compiled patterns for better performance
    CYRILLIC_PATTERN = re.compile(r'[а-яёА-ЯЁ]')
    LATIN_PATTERN = re.compile(r'[a-zA-Z]')
    WORD_PATTERN = re.compile(r'\S+|\s+')
    VOWEL_PATTERN = re.compile(r'[aeiouAEIOU]')
    
    def __init__(self):
        """Initialize language detector with cache."""
        self._word_cache: Dict[str, str] = {}
    
    def detect_segments(self, text: str) -> List[Dict[str, Any]]:
        """
        Detect language segments in mixed text.
        
        Args:
            text: Input text with potentially mixed languages
            
        Returns:
            List of segment dictionaries with 'text', 'language', and 'confidence' keys
        """
        if not text or not text.strip():
            return []
        
        segments: List[Dict[str, Any]] = []
        words = self.WORD_PATTERN.findall(text)
        
        current_segment = ""
        current_language: Optional[str] = None
        
        for word in words:
            word_stripped = word.strip()
            
            # Handle whitespace
            if not word_stripped:
                if current_segment:
                    current_segment += word
                continue
            
            # Detect word language (cached)
            word_language = self._get_word_language(word, word_stripped, current_language)
            
            # If language changed, save current segment
            if current_language and current_language != word_language and current_segment.strip():
                segments.append({
                    'text': current_segment.strip(),
                    'language': current_language,
                    'confidence': 0.95
                })
                current_segment = word
            else:
                current_segment += word
            
            current_language = word_language
        
        # Add last segment
        if current_segment.strip():
            segments.append({
                'text': current_segment.strip(),
                'language': current_language or 'ru-RU',
                'confidence': 0.95 if current_language else 0.5
            })
        
        # Merge small segments to avoid choppy switching
        merged_segments = self._merge_segments(segments)
        
        if len(merged_segments) > 1:
            logger.debug(f"Detected {len(merged_segments)} language segments in text")
        
        return merged_segments
    
    def _get_word_language(self, word: str, word_stripped: str, current_language: Optional[str]) -> str:
        """
        Get language for a word with caching.
        
        Args:
            word: Original word with whitespace/punctuation
            word_stripped: Stripped word
            current_language: Current language context
            
        Returns:
            Language code ('ru-RU' or 'en-US')
        """
        # Use cache for repeated words
        cache_key = (word_stripped.lower(), current_language)
        if cache_key in self._word_cache:
            return self._word_cache[cache_key]
        
        result = self._detect_word_language(word, word_stripped, current_language)
        
        # Cache only if cache is not too large (prevent memory bloat)
        if len(self._word_cache) < 1000:
            self._word_cache[cache_key] = result
        
        return result
    
    def _detect_word_language(self, word: str, word_stripped: str, current_language: Optional[str]) -> str:
        """
        Detect language for a single word based on character analysis.
        
        Args:
            word: Original word
            word_stripped: Stripped word
            current_language: Current language context
            
        Returns:
            Language code ('ru-RU' or 'en-US')
        """
        has_cyrillic = bool(self.CYRILLIC_PATTERN.search(word))
        has_latin = bool(self.LATIN_PATTERN.search(word))
        
        # Pure Cyrillic -> Russian
        if has_cyrillic and not has_latin:
            return 'ru-RU'
        
        # Pure Latin -> Check if it's English
        elif has_latin and not has_cyrillic:
            word_lower = word_stripped.lower().rstrip('.,!?;:')
            
            # Known English word or contains vowels or reasonable length
            if (word_lower in self.COMMON_ENGLISH_WORDS or 
                self.VOWEL_PATTERN.search(word) or 
                len(word_stripped) >= 2):
                return 'en-US'
            
            return current_language or 'en-US'
        
        # Mixed Cyrillic/Latin -> Count which dominates
        elif has_cyrillic and has_latin:
            cyrillic_count = len(self.CYRILLIC_PATTERN.findall(word))
            latin_count = len(self.LATIN_PATTERN.findall(word))
            return 'ru-RU' if cyrillic_count > latin_count else 'en-US'
        
        # No letters detected -> Use context or default to Russian
        else:
            return current_language or 'ru-RU'
    
    def _merge_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Merge tiny segments with same-language neighbors to avoid choppy single-word flips.
        
        Args:
            segments: List of detected segments
            
        Returns:
            Merged list of segments
        """
        if not segments:
            return []
        
        merged: List[Dict[str, Any]] = []
        
        for segment in segments:
            text = segment["text"].strip()
            
            if not text:
                continue
            
            # Merge with previous if same language
            if merged and merged[-1]["language"] == segment["language"]:
                merged[-1]["text"] += " " + segment["text"]
            
            # Merge very short segments (≤2 chars) with previous
            elif len(text) <= 2 and merged:
                merged[-1]["text"] += " " + segment["text"]
            
            else:
                merged.append(segment)
        
        return merged
    
    def clear_cache(self) -> None:
        """Clear the word language detection cache."""
        self._word_cache.clear()
        logger.debug("Language detector cache cleared")

"""Language detection for mixed Russian/English text"""
import re
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class LanguageDetector:
    """Detects language segments in mixed text"""
    
    # Common English words and frequent loanwords for robust detection
    COMMON_ENGLISH_WORDS = {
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
    }
    
    CYRILLIC_PATTERN = r'[а-яёА-ЯЁ]'
    LATIN_PATTERN = r'[a-zA-Z]'
    
    def detect_segments(self, text: str) -> List[Dict[str, Any]]:
        """Detect language segments in mixed text"""
        segments = []
        words = re.findall(r'\S+|\s+', text)
        
        current_segment = ""
        current_language = None
        
        for word in words:
            word_stripped = word.strip()
            
            if not word_stripped:
                if current_segment:
                    current_segment += word
                continue
            
            word_language = self._detect_word_language(word, word_stripped, current_language)
            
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
        
        # Merge small segments
        return self._merge_segments(segments)
    
    def _detect_word_language(self, word: str, word_stripped: str, current_language: str) -> str:
        """Detect language for a single word"""
        has_cyrillic = bool(re.search(self.CYRILLIC_PATTERN, word))
        has_latin = bool(re.search(self.LATIN_PATTERN, word))
        
        if has_cyrillic and not has_latin:
            return 'ru-RU'
        elif has_latin and not has_cyrillic:
            word_lower = word_stripped.lower().rstrip('.,!?;:')
            if word_lower in self.COMMON_ENGLISH_WORDS or re.search(r'[aeiouAEIOU]', word) or len(word_stripped) >= 2:
                return 'en-US'
            return current_language or 'en-US'
        elif has_cyrillic and has_latin:
            cyrillic_count = len(re.findall(self.CYRILLIC_PATTERN, word))
            latin_count = len(re.findall(self.LATIN_PATTERN, word))
            return 'ru-RU' if cyrillic_count > latin_count else 'en-US'
        else:
            return current_language or 'ru-RU'
    
    def _merge_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Merge tiny segments with same-language neighbors; avoid choppy single-word flips."""
        merged = []
        for segment in segments:
            text = segment["text"].strip()
            if not text:
                continue
            if merged and merged[-1]["language"] == segment["language"]:
                merged[-1]["text"] += " " + segment["text"]
            elif len(text) <= 2 and merged:
                merged[-1]["text"] += " " + segment["text"]
            else:
                merged.append(segment)
        if len(merged) > 1:
            logger.info(f"Detected {len(merged)} language segments")
        return merged

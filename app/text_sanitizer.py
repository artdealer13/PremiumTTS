"""
Input validation and sanitization for TTS.
Clean, validate and prepare text before synthesis.
"""
import re
from typing import Optional

from .exceptions import ValidationError


class TextSanitizer:
    """
    Sanitize and validate text input for TTS synthesis.
    Removes control characters, normalizes whitespace, validates length.
    """
    
    # Control characters to remove (except newline \n and tab \t)
    CONTROL_CHARS = re.compile(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]')
    
    # Multiple whitespace → single space
    WHITESPACE = re.compile(r'\s+')
    
    # Suspicious patterns that might break synthesis
    SUSPICIOUS_PATTERNS = [
        (re.compile(r'(<script|<iframe|javascript:)', re.IGNORECASE), 'HTML/JS code'),
        (re.compile(r'[\x80-\xff]{50,}'), 'Binary data'),
    ]
    
    @staticmethod
    def sanitize(text: str, max_length: Optional[int] = None) -> str:
        """
        Sanitize text for TTS synthesis.
        
        Args:
            text: Raw input text
            max_length: Maximum allowed length (optional)
            
        Returns:
            Clean text ready for synthesis
            
        Raises:
            ValidationError: If text is invalid or too long
            
        Example:
            >>> sanitize("Hello\\x00World  \\t test")
            'Hello World test'
        """
        if not text or not isinstance(text, str):
            raise ValidationError("Текст не может быть пустым")
        
        # Remove control characters
        text = TextSanitizer.CONTROL_CHARS.sub('', text)
        
        # Normalize whitespace
        text = TextSanitizer.WHITESPACE.sub(' ', text)
        text = text.strip()
        
        if not text:
            raise ValidationError("Текст содержит только спецсимволы или пробелы")
        
        # Check for suspicious patterns
        for pattern, description in TextSanitizer.SUSPICIOUS_PATTERNS:
            if pattern.search(text):
                raise ValidationError(f"Обнаружен подозрительный контент: {description}")
        
        # Check length
        if max_length and len(text) > max_length:
            raise ValidationError(
                f"Текст слишком длинный. Максимум {max_length:,} символов, "
                f"получено {len(text):,}"
            )
        
        return text
    
    @staticmethod
    def validate_voice(voice: str, allowed_voices: list) -> str:
        """
        Validate voice name.
        
        Args:
            voice: Voice name to validate
            allowed_voices: List of allowed voice names
            
        Returns:
            Validated voice name (lowercase, stripped)
            
        Raises:
            ValidationError: If voice is invalid
        """
        if not voice or not isinstance(voice, str):
            raise ValidationError("Голос не указан")
        
        voice = voice.strip().lower()
        
        if voice not in allowed_voices:
            raise ValidationError(
                f"Неизвестный голос: {voice}. "
                f"Доступные: {', '.join(allowed_voices)}"
            )
        
        return voice
    
    @staticmethod
    def validate_format(format: str, allowed_formats: list) -> str:
        """
        Validate audio format.
        
        Args:
            format: Format name to validate
            allowed_formats: List of allowed formats
            
        Returns:
            Validated format (lowercase, stripped)
            
        Raises:
            ValidationError: If format is invalid
        """
        if not format or not isinstance(format, str):
            raise ValidationError("Формат не указан")
        
        format = format.strip().lower()
        
        if format not in allowed_formats:
            raise ValidationError(
                f"Неподдерживаемый формат: {format}. "
                f"Доступные: {', '.join(allowed_formats)}"
            )
        
        return format
    
    @staticmethod
    def validate_sample_rate(sample_rate: str, allowed_rates: list) -> str:
        """
        Validate sample rate.
        
        Args:
            sample_rate: Sample rate to validate
            allowed_rates: List of allowed rates
            
        Returns:
            Validated sample rate
            
        Raises:
            ValidationError: If sample rate is invalid
        """
        if not sample_rate or not isinstance(sample_rate, str):
            raise ValidationError("Sample rate не указан")
        
        sample_rate = sample_rate.strip()
        
        if sample_rate not in allowed_rates:
            raise ValidationError(
                f"Неподдерживаемый sample rate: {sample_rate}. "
                f"Доступные: {', '.join(allowed_rates)}"
            )
        
        return sample_rate

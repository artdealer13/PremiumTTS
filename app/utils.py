"""
Common utility functions for the TTS application.
Provides helper functions for validation, formatting, and common operations.
"""
import re
from typing import Optional, Tuple
from pathlib import Path
from loguru import logger


class ValidationUtils:
    """Utility functions for input validation."""
    
    @staticmethod
    def is_valid_email(email: str) -> bool:
        """
        Validate email format.
        
        Args:
            email: Email address to validate
            
        Returns:
            True if valid email format
        """
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    @staticmethod
    def sanitize_filename(filename: str, max_length: int = 255) -> str:
        """
        Sanitize filename by removing/replacing invalid characters.
        
        Args:
            filename: Original filename
            max_length: Maximum allowed length
            
        Returns:
            Sanitized filename safe for filesystem
        """
        # Remove/replace invalid characters
        sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
        
        # Remove leading/trailing spaces and dots
        sanitized = sanitized.strip('. ')
        
        # Limit length
        if len(sanitized) > max_length:
            name, ext = Path(sanitized).stem, Path(sanitized).suffix
            max_name_length = max_length - len(ext)
            sanitized = name[:max_name_length] + ext
        
        return sanitized or 'unnamed'
    
    @staticmethod
    def validate_text_length(text: str, min_length: int = 1, max_length: int = 100000) -> Tuple[bool, Optional[str]]:
        """
        Validate text length.
        
        Args:
            text: Text to validate
            min_length: Minimum allowed length
            max_length: Maximum allowed length
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not text or len(text.strip()) < min_length:
            return False, f"Text must be at least {min_length} characters"
        
        if len(text) > max_length:
            return False, f"Text must not exceed {max_length:,} characters"
        
        return True, None


class FormatUtils:
    """Utility functions for formatting data."""
    
    @staticmethod
    def format_file_size(size_bytes: int) -> str:
        """
        Format file size in human-readable format.
        
        Args:
            size_bytes: Size in bytes
            
        Returns:
            Formatted string (e.g., "1.5 MB")
        """
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} TB"
    
    @staticmethod
    def format_duration(seconds: float) -> str:
        """
        Format duration in human-readable format.
        
        Args:
            seconds: Duration in seconds
            
        Returns:
            Formatted string (e.g., "2m 30s")
        """
        if seconds < 60:
            return f"{seconds:.1f}s"
        
        minutes = int(seconds // 60)
        remaining_seconds = int(seconds % 60)
        
        if minutes < 60:
            return f"{minutes}m {remaining_seconds}s"
        
        hours = int(minutes // 60)
        remaining_minutes = int(minutes % 60)
        
        return f"{hours}h {remaining_minutes}m"
    
    @staticmethod
    def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
        """
        Truncate text to specified length with suffix.
        
        Args:
            text: Text to truncate
            max_length: Maximum length (including suffix)
            suffix: Suffix to add when truncating
            
        Returns:
            Truncated text
        """
        if len(text) <= max_length:
            return text
        
        return text[:max_length - len(suffix)] + suffix


class PathUtils:
    """Utility functions for path operations."""
    
    @staticmethod
    def ensure_directory(path: Path) -> Path:
        """
        Ensure directory exists, create if needed.
        
        Args:
            path: Directory path
            
        Returns:
            The path (for chaining)
        """
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @staticmethod
    def safe_delete_file(path: Path) -> bool:
        """
        Safely delete a file if it exists.
        
        Args:
            path: File path to delete
            
        Returns:
            True if file was deleted, False otherwise
        """
        try:
            if path.exists() and path.is_file():
                path.unlink()
                return True
        except OSError as e:
            logger.debug(f"Could not delete file {path}: {e}")
        return False
    
    @staticmethod
    def get_unique_filename(directory: Path, base_name: str, extension: str) -> Path:
        """
        Get a unique filename by adding a counter if file exists.
        
        Args:
            directory: Target directory
            base_name: Base filename without extension
            extension: File extension (with or without dot)
            
        Returns:
            Unique file path
        """
        extension = extension if extension.startswith('.') else f'.{extension}'
        path = directory / f"{base_name}{extension}"
        
        if not path.exists():
            return path
        
        counter = 1
        while True:
            path = directory / f"{base_name}_{counter}{extension}"
            if not path.exists():
                return path
            counter += 1

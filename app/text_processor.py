"""
Text processing utilities for speech synthesis.
Provides intelligent text chunking for long texts.
"""
import re
from typing import List


class TextProcessor:
    """
    Text processing for TTS synthesis.
    
    Handles splitting long texts into manageable chunks while preserving
    natural language boundaries (paragraphs, sentences, words).
    """
    
    # Sentence-ending punctuation pattern
    SENTENCE_SPLIT_PATTERN = re.compile(r'([.!?]+)')
    
    @staticmethod
    def split_text(text: str, max_length: int = 4000) -> List[str]:
        """
        Split text into manageable chunks for TTS synthesis.
        
        Splitting strategy:
        1. Try to split by paragraphs (\\n\\n)
        2. If paragraph too long, split by sentences
        3. If sentence too long, split by words
        
        Args:
            text: Input text to split
            max_length: Maximum chunk size in characters (default: 4000)
            
        Returns:
            List of text chunks, each <= max_length characters
            
        Example:
            >>> processor = TextProcessor()
            >>> chunks = processor.split_text("Very long text...", max_length=100)
            >>> all(len(chunk) <= 100 for chunk in chunks)
            True
        """
        if not text or len(text) <= max_length:
            return [text] if text else []
        
        paragraphs = text.split('\n\n')
        chunks: List[str] = []
        current_chunk = ""
        
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            
            # Try to add paragraph to current chunk
            if len(current_chunk) + len(paragraph) + 2 <= max_length:
                current_chunk += ('\n\n' if current_chunk else '') + paragraph
            else:
                # Save current chunk if exists
                if current_chunk:
                    chunks.append(current_chunk.strip())
                
                # Process paragraph
                if len(paragraph) <= max_length:
                    current_chunk = paragraph
                else:
                    # Paragraph too long - split by sentences
                    sentence_chunks = TextProcessor._split_by_sentences(paragraph, max_length)
                    chunks.extend(sentence_chunks[:-1])
                    current_chunk = sentence_chunks[-1] if sentence_chunks else ""
        
        # Add remaining chunk
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return [chunk for chunk in chunks if chunk.strip()]
    
    @staticmethod
    def _split_by_sentences(text: str, max_length: int) -> List[str]:
        """
        Split text by sentences.
        
        Args:
            text: Text to split
            max_length: Maximum chunk size
            
        Returns:
            List of sentence-based chunks
        """
        # Split on sentence boundaries (.!?)
        parts = TextProcessor.SENTENCE_SPLIT_PATTERN.split(text)
        sentences: List[str] = []
        
        # Recombine text with punctuation
        for i in range(0, len(parts), 2):
            if i + 1 < len(parts):
                sentence = parts[i] + parts[i + 1]
            else:
                sentence = parts[i]
            
            sentence = sentence.strip()
            if sentence:
                sentences.append(sentence)
        
        # Group sentences into chunks
        chunks: List[str] = []
        current_chunk = ""
        
        for sentence in sentences:
            # If sentence fits in current chunk
            if len(current_chunk) + len(sentence) + 1 <= max_length:
                current_chunk += (' ' if current_chunk else '') + sentence
            else:
                # Save current chunk
                if current_chunk:
                    chunks.append(current_chunk.strip())
                
                # Handle very long sentences
                if len(sentence) > max_length:
                    word_chunks = TextProcessor._split_by_words(sentence, max_length)
                    chunks.extend(word_chunks[:-1])
                    current_chunk = word_chunks[-1] if word_chunks else ""
                else:
                    current_chunk = sentence
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    @staticmethod
    def _split_by_words(text: str, max_length: int) -> List[str]:
        """
        Split text by words when all else fails.
        
        Args:
            text: Text to split
            max_length: Maximum chunk size
            
        Returns:
            List of word-based chunks
        """
        words = text.split()
        chunks: List[str] = []
        current_chunk = ""
        
        for word in words:
            if len(current_chunk) + len(word) + 1 <= max_length:
                current_chunk += (' ' if current_chunk else '') + word
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                
                # Handle extremely long words (rare, but possible)
                if len(word) > max_length:
                    # Force split the word
                    chunks.append(word[:max_length])
                    current_chunk = word[max_length:]
                else:
                    current_chunk = word
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks


# Legacy function for backward compatibility
def split_text(text: str, max_length: int = 4000) -> List[str]:
    """
    Legacy function - calls TextProcessor.split_text().
    
    Kept for backward compatibility. New code should use TextProcessor class.
    """
    return TextProcessor.split_text(text, max_length)

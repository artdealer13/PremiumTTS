"""
Book Reader API - Interactive reading with synchronized text highlighting
Modern 2026 feature: like Yandex Reader with TTS
"""
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import re

from .synthesis import SynthesisPipeline
from .text_processor import TextProcessor
from .exceptions import ValidationError

logger = logging.getLogger(__name__)


class BookReader:
    """
    Interactive book reader with synchronized audio and text highlighting.
    
    Features:
    - Split book into sentences with timestamps
    - Generate audio for each sentence
    - Return synchronized data for frontend highlighting
    - Support for .txt books
    """
    
    # Maximum book size (characters)
    MAX_BOOK_SIZE = 500_000  # 500K chars ~ 200 pages
    
    # Sentence splitting pattern (improved for books)
    SENTENCE_PATTERN = re.compile(
        r'([^.!?]+[.!?]+(?:\s+|$))|'  # Normal sentences
        r'([^.!?\n]+(?:\n|$))'         # Line breaks as sentence boundary
    )
    
    def __init__(
        self,
        synthesis_pipeline: SynthesisPipeline,
        audio_dir: Path,
    ):
        """
        Initialize book reader.
        
        Args:
            synthesis_pipeline: TTS synthesis pipeline
            audio_dir: Directory to save audio files
        """
        self.synthesis = synthesis_pipeline
        self.audio_dir = audio_dir
    
    def validate_book(self, text: str) -> None:
        """
        Validate book text.
        
        Args:
            text: Book content
            
        Raises:
            ValidationError: If validation fails
        """
        if not text or not text.strip():
            raise ValidationError("Book text cannot be empty")
        
        if len(text) > self.MAX_BOOK_SIZE:
            raise ValidationError(
                f"Book too large. Maximum {self.MAX_BOOK_SIZE:,} characters "
                f"(~{self.MAX_BOOK_SIZE // 2500} pages)"
            )
    
    def split_into_sentences(self, text: str) -> List[str]:
        """
        Split book text into sentences for synchronized reading.
        
        Strategy:
        - Split by sentence boundaries (. ! ?)
        - Keep reasonable sentence length (not too short/long)
        - Merge very short sentences
        - Preserve paragraph structure
        
        Args:
            text: Book text
            
        Returns:
            List of sentence strings
        """
        # Clean text
        text = text.strip()
        
        # Split into sentences
        raw_sentences = []
        for match in self.SENTENCE_PATTERN.finditer(text):
            sentence = match.group(0).strip()
            if sentence:
                raw_sentences.append(sentence)
        
        # Merge very short sentences (< 10 chars) with next
        sentences = []
        buffer = ""
        
        for sentence in raw_sentences:
            if buffer:
                sentence = buffer + " " + sentence
                buffer = ""
            
            # If sentence is very short, buffer it
            if len(sentence) < 10 and sentences:
                sentences[-1] += " " + sentence
            elif len(sentence) < 10:
                buffer = sentence
            else:
                sentences.append(sentence)
        
        # Add remaining buffer
        if buffer and sentences:
            sentences[-1] += " " + buffer
        elif buffer:
            sentences.append(buffer)
        
        logger.info(f"Split book into {len(sentences)} sentences")
        return sentences
    
    async def prepare_book_reading(
        self,
        text: str,
        language: str = "ru-RU",
        voice: str = "oksana",
        voice_ru: Optional[str] = None,
        voice_en: Optional[str] = None,
        format: str = "mp3",
        sample_rate: str = "48000",
    ) -> Dict[str, Any]:
        """
        Prepare book for interactive reading.
        
        Generates audio for each sentence and returns synchronized data.
        
        Args:
            text: Book content
            language: Language (ru-RU, en-US, or mixed)
            voice: Voice for single language
            voice_ru: Russian voice for mixed
            voice_en: English voice for mixed
            format: Audio format
            sample_rate: Sample rate
            
        Returns:
            Dictionary with:
            - sentences: List of sentence texts
            - audio_segments: List of audio file paths
            - timestamps: Estimated timestamps for each sentence
            - total_duration: Estimated total duration
            - metadata: Book info
        """
        # Validate
        self.validate_book(text)
        
        # Split into sentences
        sentences = self.split_into_sentences(text)
        
        if not sentences:
            raise ValidationError("Could not split book into sentences")
        
        logger.info(f"Processing {len(sentences)} sentences for reading")
        
        # Generate audio for each sentence
        audio_segments = []
        timestamps = []
        current_time = 0.0
        
        # Batch synthesis (process in chunks to avoid memory issues)
        batch_size = 10
        
        for i in range(0, len(sentences), batch_size):
            batch = sentences[i:i + batch_size]
            
            for sentence in batch:
                try:
                    # Synthesize this sentence
                    result = await self.synthesis.run(
                        text=sentence,
                        language=language,
                        voice=voice,
                        voice_ru=voice_ru or voice,
                        voice_en=voice_en or "john",
                        format=format,
                        sample_rate=sample_rate,
                    )
                    
                    audio_segments.append({
                        'path': result['path'],
                        'filename': result['filename'],
                    })
                    
                    # Estimate duration (rough: ~150 words per minute = 2.5 words/sec)
                    word_count = len(sentence.split())
                    estimated_duration = word_count / 2.5
                    
                    timestamps.append({
                        'start': current_time,
                        'end': current_time + estimated_duration,
                        'duration': estimated_duration,
                    })
                    
                    current_time += estimated_duration
                    
                except Exception as e:
                    logger.error(f"Failed to synthesize sentence {i}: {e}")
                    # Use silence for failed segments
                    audio_segments.append({
                        'path': None,
                        'filename': None,
                        'error': str(e),
                    })
                    timestamps.append({
                        'start': current_time,
                        'end': current_time + 1.0,
                        'duration': 1.0,
                    })
                    current_time += 1.0
            
            # Small delay between batches
            if i + batch_size < len(sentences):
                await asyncio.sleep(0.1)
        
        logger.info(
            f"Book reading prepared: {len(sentences)} sentences, "
            f"~{current_time / 60:.1f} minutes"
        )
        
        return {
            'sentences': sentences,
            'audio_segments': audio_segments,
            'timestamps': timestamps,
            'total_duration': current_time,
            'metadata': {
                'sentence_count': len(sentences),
                'character_count': len(text),
                'estimated_duration_minutes': current_time / 60,
                'language': language,
                'voice': voice,
                'created_at': datetime.now().isoformat(),
            }
        }

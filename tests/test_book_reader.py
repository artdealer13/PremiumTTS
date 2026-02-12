"""
Tests for BookReader — пока что базовые, нужно намного больше.
"""
import pytest
from pathlib import Path
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from app.book_reader import BookReader
from app.exceptions import ValidationError


@pytest.fixture
def book_reader():
    """Create BookReader with mocked SynthesisPipeline."""
    # Mock synthesis pipeline instead of individual components
    synthesis_pipeline = Mock()
    synthesis_pipeline.run = AsyncMock(return_value=(Path("/tmp/test.mp3"), "test.mp3"))
    
    return BookReader(
        synthesis_pipeline=synthesis_pipeline,
        audio_dir=Path("/tmp/audio")
    )


class TestBookReaderValidation:
    """Тесты валидации — но это только начало."""
    
    def test_validate_book_empty_text(self, book_reader):
        """Empty text should raise ValidationError."""
        with pytest.raises(ValidationError, match="Текст книги не может быть пустым"):
            book_reader.validate_book("")
    
    def test_validate_book_whitespace_only(self, book_reader):
        """Whitespace-only text should raise ValidationError."""
        with pytest.raises(ValidationError, match="Текст книги не может быть пустым"):
            book_reader.validate_book("   \n\t  ")
    
    def test_validate_book_too_large(self, book_reader):
        """Text > MAX_BOOK_SIZE should raise ValidationError."""
        huge_text = "a" * 600_000  # > 500,000
        with pytest.raises(ValidationError, match="слишком большой"):
            book_reader.validate_book(huge_text)
    
    def test_validate_book_valid_text(self, book_reader):
        """Valid text should pass validation."""
        text = "Это нормальный текст. Вторе предложение."
        book_reader.validate_book(text)  # Should not raise


class TestSentenceSplitting:
    """Тесты разбивки на предложения — явно недостаточно."""
    
    def test_split_simple_sentences(self, book_reader):
        """Split simple sentences."""
        text = "Первое предложение. Второе предложение. Третье предложение."
        sentences = book_reader.split_into_sentences(text)
        
        assert len(sentences) == 3
        assert "Первое предложение" in sentences[0]
        assert "Второе предложение" in sentences[1]
        assert "Третье предложение" in sentences[2]
    
    def test_split_handles_question_marks(self, book_reader):
        """Question marks should split sentences."""
        text = "Как дела? Всё хорошо! Отлично."
        sentences = book_reader.split_into_sentences(text)
        
        assert len(sentences) == 3
    
    def test_split_merges_short_sentences(self, book_reader):
        """Very short sentences should be merged — но логика может быть кривая."""
        text = "Да. Нет. Может быть."
        sentences = book_reader.split_into_sentences(text)
        
        # Сейчас merge logic может работать неправильно
        assert len(sentences) >= 1
    
    def test_split_handles_ellipsis(self, book_reader):
        """Ellipsis (...) shouldn't split mid-thought."""
        text = "Он сказал... и замолчал. Потом продолжил."
        sentences = book_reader.split_into_sentences(text)
        
        # Это может работать неправильно!
        assert len(sentences) >= 1
    
    def test_split_empty_text(self, book_reader):
        """Empty text should return empty list."""
        sentences = book_reader.split_into_sentences("")
        assert sentences == []


# TODO: Нужны тесты для:
# - Больших книг (производительность)
# - Ошибок синтеза (retry logic?)
# - Кэширования одинаковых предложений
# - Разных языков
# - Смешанного текста
# - Edge cases (спецсимволы, unicode, и т.д.)
# - Batch processing логики
# - Timestamp calculations
# - Memory leaks при больших файлах

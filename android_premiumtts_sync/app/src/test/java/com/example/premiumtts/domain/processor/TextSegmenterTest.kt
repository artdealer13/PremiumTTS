package com.example.premiumtts.domain.processor

import com.example.premiumtts.data.model.TextSegment
import org.junit.Assert.*
import org.junit.Test

/**
 * Тесты для TextSegmenter - разбиение текста на сегменты для подсветки
 */
class TextSegmenterTest {

    @Test
    fun `segmentText разбивает текст на предложения`() {
        val text = "Первое предложение. Второе предложение! Третье предложение?"
        
        val segments = TextSegmenter.segmentText(text)
        
        assertEquals(3, segments.size)
        assertEquals("Первое предложение.", segments[0].text)
        assertEquals("Второе предложение!", segments[1].text)
        assertEquals("Третье предложение?", segments[2].text)
    }

    @Test
    fun `segmentText возвращает пустой список для пустого текста`() {
        val segments = TextSegmenter.segmentText("")
        
        assertTrue(segments.isEmpty())
    }

    @Test
    fun `segmentText обрабатывает текст без знаков препинания`() {
        val text = "Текст без знаков препинания"
        
        val segments = TextSegmenter.segmentText(text)
        
        assertEquals(1, segments.size)
        assertEquals(text, segments[0].text)
    }

    @Test
    fun `splitLongSentence разбивает длинное предложение`() {
        val longSentence = (1..200).joinToString(" ") { "word" }
        
        val parts = TextSegmenter.splitLongSentence(longSentence, maxLength = 100)
        
        assertTrue(parts.size > 1)
        assertTrue(parts.all { it.length <= 100 })
    }

    @Test
    fun `splitLongSentence не разбивает короткое предложение`() {
        val sentence = "Короткое предложение"
        
        val parts = TextSegmenter.splitLongSentence(sentence, maxLength = 1000)
        
        assertEquals(1, parts.size)
        assertEquals(sentence, parts[0])
    }

    @Test
    fun `getContext возвращает сегменты вокруг текущего`() {
        val segments = (0..10).map { index ->
            TextSegment(index, "Sentence $index", false)
        }
        
        val context = TextSegmenter.getContext(segments, currentIndex = 5, contextSize = 2)
        
        assertEquals(5, context.size) // 2 до + текущий + 2 после
        assertEquals(3, context.first().index)
        assertEquals(7, context.last().index)
        assertTrue(context[2].isHighlighted) // Текущий (индекс 5) должен быть подсвечен
    }

    @Test
    fun `getContext обрабатывает границы списка`() {
        val segments = (0..5).map { index ->
            TextSegment(index, "Sentence $index", false)
        }
        
        // Начало списка
        val contextAtStart = TextSegmenter.getContext(segments, currentIndex = 0, contextSize = 3)
        assertTrue(contextAtStart.first().index == 0)
        assertTrue(contextAtStart[0].isHighlighted)
        
        // Конец списка
        val contextAtEnd = TextSegmenter.getContext(segments, currentIndex = 5, contextSize = 3)
        assertTrue(contextAtEnd.last().index == 5)
        assertTrue(contextAtEnd.last().isHighlighted)
    }

    @Test
    fun `segmentText индексирует сегменты последовательно`() {
        val text = "Раз. Два. Три."
        
        val segments = TextSegmenter.segmentText(text)
        
        assertEquals(0, segments[0].index)
        assertEquals(1, segments[1].index)
        assertEquals(2, segments[2].index)
    }

    @Test
    fun `segmentText фильтрует пустые сегменты`() {
        val text = "Текст.  .  Еще текст."
        
        val segments = TextSegmenter.segmentText(text)
        
        assertTrue(segments.all { it.text.isNotBlank() })
    }
}

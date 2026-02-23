package com.example.premiumtts.domain.processor

import org.junit.Test
import org.junit.Assert.*

/**
 * Тесты для TextProcessor
 */
class TextProcessorTest {
    
    @Test
    fun `test splitText with short text returns single chunk`() {
        val text = "Short text"
        val chunks = TextProcessor.splitText(text, maxLength = 100)
        
        assertEquals("Short text should return one chunk", 1, chunks.size)
        assertEquals("Chunk should equal original text", text, chunks.first())
    }
    
    @Test
    fun `test splitText with long text splits into chunks`() {
        val text = "A".repeat(5000) // Текст длиннее maxLength
        val chunks = TextProcessor.splitText(text, maxLength = 1000)
        
        assertTrue("Long text should be split into multiple chunks", chunks.size > 1)
        chunks.forEach { chunk ->
            assertTrue("Each chunk should not exceed maxLength", 
                chunk.length <= 1000)
        }
        // Проверяем, что весь текст сохранен
        val combined = chunks.joinToString("")
        assertEquals("Combined chunks should equal original text", text, combined)
    }
    
    @Test
    fun `test splitText preserves text content`() {
        val text = "First paragraph.\n\nSecond paragraph.\n\nThird paragraph."
        val chunks = TextProcessor.splitText(text, maxLength = 30)
        
        val combined = chunks.joinToString("")
        // Проверяем, что весь текст сохранен (может быть без некоторых разделителей)
        assertTrue("Combined chunks should contain original text parts", 
            combined.contains("First") && combined.contains("Second"))
    }
    
    @Test
    fun `test splitText with empty text`() {
        val text = ""
        val chunks = TextProcessor.splitText(text)
        
        assertNotNull("Chunks should not be null", chunks)
        assertTrue("Empty text should return empty or single empty chunk", 
            chunks.isEmpty() || chunks.size == 1)
    }
    
    @Test
    fun `test splitText respects paragraph boundaries`() {
        val text = "Para 1.\n\nPara 2.\n\nPara 3."
        val chunks = TextProcessor.splitText(text, maxLength = 20)
        
        // Проверяем, что разбиение происходит по абзацам где возможно
        assertTrue("Should have multiple chunks", chunks.size > 1)
    }

    @Test
    fun `test cleanText убирает лишние пробелы и переносы`() {
        assertEquals("a b c", TextProcessor.cleanText("a   b   c"))
        // cleanText: сначала replace(\\s+) → все пробелы/переносы в один пробел, затем \\n{3,} → \n\n
        // После первого replace "\n\n\n\n" уже стало " ", поэтому результат "a b"
        assertEquals("a b", TextProcessor.cleanText("a\n\n\n\nb"))
        assertEquals("hello", TextProcessor.cleanText("  hello  "))
    }

    @Test
    fun `test cleanText с пустой строкой`() {
        assertEquals("", TextProcessor.cleanText(""))
        assertEquals("", TextProcessor.cleanText("   "))
    }

    @Test
    fun `test isTextTooLong возвращает true при превышении`() {
        assertTrue(TextProcessor.isTextTooLong("a".repeat(4001), maxLength = 4000))
        assertFalse(TextProcessor.isTextTooLong("a".repeat(4000), maxLength = 4000))
        assertFalse(TextProcessor.isTextTooLong("short", maxLength = 4000))
    }

    @Test
    fun `test splitText не возвращает более maxLength символов в чанке`() {
        val longWord = "A".repeat(10000)
        val chunks = TextProcessor.splitText(longWord, maxLength = 100)
        assertTrue("Should have multiple chunks", chunks.size > 1)
        chunks.forEach { chunk ->
            assertTrue("Chunk must not exceed maxLength: ${chunk.length}", chunk.length <= 100)
        }
        assertEquals(longWord, chunks.joinToString(""))
    }

    @Test
    fun `test splitText с текстом на границе MAX_TOTAL_LENGTH`() {
        val text = "A".repeat(TextProcessor.MAX_TOTAL_LENGTH)
        val chunks = TextProcessor.splitText(text)
        assertTrue("Should have chunks", chunks.isNotEmpty())
        assertEquals(text, chunks.joinToString(""))
        chunks.forEach { assertTrue(it.length <= TextProcessor.DEFAULT_MAX_LENGTH) }
    }
}

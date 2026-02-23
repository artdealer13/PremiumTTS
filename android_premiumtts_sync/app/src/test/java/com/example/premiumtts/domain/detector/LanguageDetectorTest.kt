package com.example.premiumtts.domain.detector

import org.junit.Test
import org.junit.Assert.*

/**
 * Тесты для LanguageDetector
 */
class LanguageDetectorTest {
    
    private val detector = LanguageDetector()
    
    @Test
    fun `test detectSegments with Russian text`() {
        val text = "Привет, как дела?"
        val segments = detector.detectSegments(text)
        
        assertNotNull("Segments should not be null", segments)
        assertTrue("Should have at least one segment", segments.isNotEmpty())
        assertEquals("Should detect Russian", "ru-RU", segments.first().language)
    }
    
    @Test
    fun `test detectSegments with English text`() {
        val text = "Hello, how are you?"
        val segments = detector.detectSegments(text)
        
        assertNotNull("Segments should not be null", segments)
        assertTrue("Should have at least one segment", segments.isNotEmpty())
        assertEquals("Should detect English", "en-US", segments.first().language)
    }
    
    @Test
    fun `test detectSegments with mixed text`() {
        val text = "Hello, привет!"
        val segments = detector.detectSegments(text)
        
        assertNotNull("Segments should not be null", segments)
        assertTrue("Should have segments", segments.isNotEmpty())
        // Может быть несколько сегментов для смешанного текста
    }
    
    @Test
    fun `test detectSegments with empty text`() {
        val text = ""
        val segments = detector.detectSegments(text)
        
        assertNotNull("Segments should not be null", segments)
        assertTrue("Empty text should return empty list", segments.isEmpty())
    }
}

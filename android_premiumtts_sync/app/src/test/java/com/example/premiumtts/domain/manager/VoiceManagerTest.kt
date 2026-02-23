package com.example.premiumtts.domain.manager

import org.junit.Test
import org.junit.Assert.*

/**
 * Тесты для VoiceManager
 */
class VoiceManagerTest {
    
    private val voiceManager = VoiceManager()
    
    @Test
    fun `test getVoicesForLanguage returns Russian voices`() {
        val voices = voiceManager.getVoicesForLanguage("ru-RU")
        
        assertNotNull("Voices should not be null", voices)
        assertTrue("Should have Russian voices", voices.isNotEmpty())
        assertTrue("All voices should be Russian", 
            voices.all { it.language == "ru-RU" })
    }
    
    @Test
    fun `test getVoicesForLanguage returns English voices`() {
        val voices = voiceManager.getVoicesForLanguage("en-US")
        
        assertNotNull("Voices should not be null", voices)
        assertTrue("Should have English voices", voices.isNotEmpty())
        assertTrue("All voices should be English", 
            voices.all { it.language == "en-US" })
    }
    
    @Test
    fun `test getVoicesForLanguage returns empty for unknown language`() {
        val voices = voiceManager.getVoicesForLanguage("unknown")
        
        assertNotNull("Voices should not be null", voices)
        assertTrue("Should return empty list for unknown language", voices.isEmpty())
    }
    
    @Test
    fun `test all voices have required fields`() {
        val ruVoices = voiceManager.getVoicesForLanguage("ru-RU")
        val enVoices = voiceManager.getVoicesForLanguage("en-US")
        
        val allVoices = ruVoices + enVoices
        
        allVoices.forEach { voice ->
            assertNotNull("Voice ID should not be null", voice.id)
            assertNotNull("Voice name should not be null", voice.name)
            assertNotNull("Voice language should not be null", voice.language)
            assertNotNull("Voice gender should not be null", voice.gender)
            assertTrue("Voice ID should not be empty", voice.id.isNotEmpty())
            assertTrue("Voice name should not be empty", voice.name.isNotEmpty())
        }
    }
}

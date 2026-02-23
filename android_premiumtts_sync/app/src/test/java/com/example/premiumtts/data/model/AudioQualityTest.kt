package com.example.premiumtts.data.model

import org.junit.Assert.*
import org.junit.Test

/**
 * Тесты для AudioQuality - проверка новой функциональности выбора качества
 */
class AudioQualityTest {

    @Test
    fun `LOW quality должен иметь правильные параметры`() {
        val quality = AudioQuality.LOW
        
        assertEquals("Низкое (Экономия трафика)", quality.displayName)
        assertEquals("22050", quality.sampleRate)
        assertEquals("64000", quality.bitrate)
    }

    @Test
    fun `MEDIUM quality должен иметь правильные параметры`() {
        val quality = AudioQuality.MEDIUM
        
        assertEquals("Среднее", quality.displayName)
        assertEquals("48000", quality.sampleRate)
        assertEquals("128000", quality.bitrate)
    }

    @Test
    fun `HIGH quality должен иметь правильные параметры`() {
        val quality = AudioQuality.HIGH
        
        assertEquals("Высокое (Премиум)", quality.displayName)
        assertEquals("48000", quality.sampleRate)
        assertEquals("192000", quality.bitrate)
    }

    @Test
    fun `fromDisplayName должен возвращать правильный качество для LOW`() {
        val quality = AudioQuality.fromDisplayName("Низкое (Экономия трафика)")
        
        assertEquals(AudioQuality.LOW, quality)
    }

    @Test
    fun `fromDisplayName должен возвращать правильный качество для MEDIUM`() {
        val quality = AudioQuality.fromDisplayName("Среднее")
        
        assertEquals(AudioQuality.MEDIUM, quality)
    }

    @Test
    fun `fromDisplayName должен возвращать правильный качество для HIGH`() {
        val quality = AudioQuality.fromDisplayName("Высокое (Премиум)")
        
        assertEquals(AudioQuality.HIGH, quality)
    }

    @Test
    fun `fromDisplayName должен возвращать MEDIUM для неизвестного имени`() {
        val quality = AudioQuality.fromDisplayName("Неизвестное качество")
        
        assertEquals(AudioQuality.MEDIUM, quality)
    }

    @Test
    fun `fromDisplayName должен возвращать MEDIUM для пустой строки`() {
        val quality = AudioQuality.fromDisplayName("")
        
        assertEquals(AudioQuality.MEDIUM, quality)
    }

    @Test
    fun `values должен возвращать все три качества`() {
        val values = AudioQuality.values()
        
        assertEquals(3, values.size)
        assertTrue(values.contains(AudioQuality.LOW))
        assertTrue(values.contains(AudioQuality.MEDIUM))
        assertTrue(values.contains(AudioQuality.HIGH))
    }

    @Test
    fun `valueOf должен возвращать правильное качество по имени`() {
        assertEquals(AudioQuality.LOW, AudioQuality.valueOf("LOW"))
        assertEquals(AudioQuality.MEDIUM, AudioQuality.valueOf("MEDIUM"))
        assertEquals(AudioQuality.HIGH, AudioQuality.valueOf("HIGH"))
    }

    @Test
    fun `LOW должен иметь самый низкий sample rate`() {
        val lowRate = AudioQuality.LOW.sampleRate.toInt()
        val mediumRate = AudioQuality.MEDIUM.sampleRate.toInt()
        val highRate = AudioQuality.HIGH.sampleRate.toInt()
        
        assertTrue("LOW sample rate должен быть ниже MEDIUM", lowRate < mediumRate)
        assertTrue("LOW sample rate должен быть ниже HIGH", lowRate <= highRate)
    }

    @Test
    fun `Bitrate должен увеличиваться с качеством`() {
        val lowBitrate = AudioQuality.LOW.bitrate.toInt()
        val mediumBitrate = AudioQuality.MEDIUM.bitrate.toInt()
        val highBitrate = AudioQuality.HIGH.bitrate.toInt()
        
        assertTrue("MEDIUM bitrate должен быть выше LOW", mediumBitrate > lowBitrate)
        assertTrue("HIGH bitrate должен быть выше MEDIUM", highBitrate > mediumBitrate)
    }
}

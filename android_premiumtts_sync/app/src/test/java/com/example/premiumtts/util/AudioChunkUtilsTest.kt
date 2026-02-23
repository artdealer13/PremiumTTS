package com.example.premiumtts.util

import org.junit.Assert.*
import org.junit.Test

/**
 * Тесты для AudioChunkUtils — объединение MP3-чанков.
 */
class AudioChunkUtilsTest {

    @Test
    fun `concatenate пустой список возвращает пустой массив`() {
        val result = AudioChunkUtils.concatenate(emptyList())
        assertArrayEquals(ByteArray(0), result)
    }

    @Test
    fun `concatenate один чанк возвращает его без изменений`() {
        val chunk = byteArrayOf(1, 2, 3, 4, 5)
        val result = AudioChunkUtils.concatenate(listOf(chunk))
        assertArrayEquals(chunk, result)
    }

    @Test
    fun `concatenate два чанка склеивает в правильном порядке`() {
        val chunk1 = byteArrayOf(1, 2, 3)
        val chunk2 = byteArrayOf(4, 5, 6)
        val result = AudioChunkUtils.concatenate(listOf(chunk1, chunk2))
        assertArrayEquals(byteArrayOf(1, 2, 3, 4, 5, 6), result)
    }

    @Test
    fun `concatenate несколько чанков сохраняет порядок`() {
        val chunks = listOf(
            byteArrayOf(1, 2),
            byteArrayOf(3, 4),
            byteArrayOf(5, 6, 7)
        )
        val result = AudioChunkUtils.concatenate(chunks)
        assertEquals(7, result.size)
        assertArrayEquals(byteArrayOf(1, 2, 3, 4, 5, 6, 7), result)
    }

    @Test
    fun `concatenate не модифицирует исходные чанки`() {
        val chunk1 = byteArrayOf(1, 2)
        val chunk2 = byteArrayOf(3, 4)
        val original1 = chunk1.copyOf()
        val original2 = chunk2.copyOf()
        AudioChunkUtils.concatenate(listOf(chunk1, chunk2))
        assertArrayEquals(original1, chunk1)
        assertArrayEquals(original2, chunk2)
    }
}

package com.example.premiumtts.util

/**
 * Утилита для объединения аудио-чанков (MP3 от SpeechKit — одинаковый формат).
 * Склеивание байтов работает для потокового MP3.
 */
object AudioChunkUtils {

    /**
     * Объединяет несколько ByteArray в один.
     * @param chunks список чанков в порядке воспроизведения
     * @return объединённый массив байтов
     */
    fun concatenate(chunks: List<ByteArray>): ByteArray {
        if (chunks.isEmpty()) return ByteArray(0)
        if (chunks.size == 1) return chunks.first()
        val totalSize = chunks.sumOf { it.size }
        return ByteArray(totalSize).apply {
            var offset = 0
            for (chunk in chunks) {
                chunk.copyInto(this, offset)
                offset += chunk.size
            }
        }
    }
}

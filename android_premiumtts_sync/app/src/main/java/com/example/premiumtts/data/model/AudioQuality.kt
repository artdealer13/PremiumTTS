package com.example.premiumtts.data.model

/**
 * Качество аудио для синтеза речи
 */
enum class AudioQuality(
    val displayName: String,
    val sampleRate: String,
    val bitrate: String
) {
    LOW("Низкое (Экономия трафика)", "22050", "64000"),
    MEDIUM("Среднее", "48000", "128000"),
    HIGH("Высокое (Премиум)", "48000", "192000");
    
    companion object {
        fun fromDisplayName(name: String): AudioQuality {
            return values().find { it.displayName == name } ?: MEDIUM
        }
    }
}

package com.example.premiumtts.domain.manager

import com.example.premiumtts.data.model.Voice

class VoiceManager {
    companion object {
        private val VOICE_MAP = mapOf(
            "ru-RU" to listOf(
                Voice("oksana", "Оксана", "ru-RU", "female", true),
                Voice("jane", "Джейн", "ru-RU", "female", true),
                Voice("omazh", "Омаж", "ru-RU", "female", true),
                Voice("zahar", "Захар", "ru-RU", "male", true),
                Voice("ermil", "Ермил", "ru-RU", "male", true),
                Voice("filipp", "Филипп", "ru-RU", "male", true),  // filipp — только ru-RU (Yandex API)
                Voice("alena", "Алена", "ru-RU", "female", true)    // alena — только ru-RU (Yandex API)
            ),
            "en-US" to listOf(
                Voice("amira", "Amira", "en-US", "female", true),
                Voice("john", "John", "en-US", "male", true)
            )
        )
    }
    
    /**
     * Получить список голосов для указанного языка
     */
    fun getVoicesForLanguage(language: String): List<Voice> {
        return VOICE_MAP[language] ?: emptyList()
    }
    
    /**
     * Получить голос по ID
     */
    fun getVoiceById(voiceId: String, language: String): Voice? {
        return getVoicesForLanguage(language).find { it.id == voiceId }
    }
    
    /**
     * Получить голос по умолчанию для языка
     */
    fun getDefaultVoice(language: String): Voice? {
        return getVoicesForLanguage(language).firstOrNull()
    }
    
    /**
     * Получить все доступные языки
     */
    fun getAvailableLanguages(): List<String> {
        return VOICE_MAP.keys.toList()
    }
}

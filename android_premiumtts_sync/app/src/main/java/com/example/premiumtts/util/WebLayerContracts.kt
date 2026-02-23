package com.example.premiumtts.util

/**
 * Контракты web-layer, перенесенные из Python версии.
 * Цель: стабильная нормализация/валидация и предсказуемые error-коды.
 */
object WebLayerContracts {

    /**
     * Нормализация output type (совместимо с python normalize_output_type).
     */
    fun normalizeOutputType(value: String?): String {
        val normalized = value?.trim()?.lowercase()
        return when (normalized) {
            "combined", "separate" -> normalized
            else -> "combined"
        }
    }

    /**
     * Валидация языка для preview (совместимо с python ensure_preview_language).
     * Бросает IllegalArgumentException для неподдерживаемых языков.
     */
    fun ensurePreviewLanguage(language: String?): String {
        return when (language) {
            "ru-RU", "en-US" -> language
            else -> throw IllegalArgumentException("Unsupported preview language: ${language ?: "null"}")
        }
    }

    /**
     * Стабильный mapping HTTP status -> internal error code
     * (совместимо с python build_error_detail contract).
     */
    fun mapErrorCode(status: Int): String {
        return when (status) {
            400 -> "VALIDATION_ERROR"
            401 -> "YANDEX_AUTH"
            500 -> "SYNTHESIS_INTERNAL"
            else -> "SYNTHESIS_ERROR"
        }
    }
}

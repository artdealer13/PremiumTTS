package com.example.premiumtts.util

/**
 * Structured error detail for stable UI and analytics contracts.
 */
data class ErrorDetail(
    val status: Int,
    val code: String,
    val message: String,
)

object ErrorDetailMapper {

    fun fromStatus(status: Int, message: String): ErrorDetail {
        return ErrorDetail(
            status = status,
            code = WebLayerContracts.mapErrorCode(status),
            message = message,
        )
    }

    fun fromMessage(message: String): ErrorDetail {
        val normalized = message.lowercase()

        val status = when {
            normalized.contains("авториза") || normalized.contains("forbidden") || normalized.contains("доступ запрещ") -> 401
            normalized.contains("лимит") || normalized.contains("429") -> 429
            normalized.contains("сеть") || normalized.contains("internet") || normalized.contains("timeout") -> 503
            normalized.contains("введите текст") || normalized.contains("выберите голос") || normalized.contains("слишком длин") -> 400
            else -> 500
        }

        val code = when (status) {
            429 -> "YANDEX_RATE_LIMIT"
            503 -> "NETWORK_OR_TIMEOUT"
            else -> WebLayerContracts.mapErrorCode(status)
        }

        return ErrorDetail(status = status, code = code, message = message)
    }
}

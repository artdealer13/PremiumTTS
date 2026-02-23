package com.example.premiumtts.util

import org.junit.Assert.assertEquals
import org.junit.Test

class ErrorDetailMapperTest {

    @Test
    fun `fromStatus uses stable web layer code mapping`() {
        val detail = ErrorDetailMapper.fromStatus(401, "Auth failed")
        assertEquals(401, detail.status)
        assertEquals("YANDEX_AUTH", detail.code)
        assertEquals("Auth failed", detail.message)
    }

    @Test
    fun `fromMessage maps validation errors`() {
        val detail = ErrorDetailMapper.fromMessage("Введите текст для синтеза")
        assertEquals(400, detail.status)
        assertEquals("VALIDATION_ERROR", detail.code)
    }

    @Test
    fun `fromMessage maps auth errors`() {
        val detail = ErrorDetailMapper.fromMessage("Ошибка авторизации. Проверьте API ключи")
        assertEquals(401, detail.status)
        assertEquals("YANDEX_AUTH", detail.code)
    }

    @Test
    fun `fromMessage maps rate limit errors`() {
        val detail = ErrorDetailMapper.fromMessage("Превышен лимит запросов. Подождите немного")
        assertEquals(429, detail.status)
        assertEquals("YANDEX_RATE_LIMIT", detail.code)
    }

    @Test
    fun `fromMessage maps network errors`() {
        val detail = ErrorDetailMapper.fromMessage("Ошибка сети. Проверьте подключение к интернету")
        assertEquals(503, detail.status)
        assertEquals("NETWORK_OR_TIMEOUT", detail.code)
    }
}

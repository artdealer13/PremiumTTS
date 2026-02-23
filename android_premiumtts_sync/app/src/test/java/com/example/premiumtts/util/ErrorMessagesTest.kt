package com.example.premiumtts.util

import org.junit.Test
import org.junit.Assert.*

/**
 * Тесты для ErrorMessages — проверка централизованных сообщений об ошибках.
 */
class ErrorMessagesTest {

    @Test
    fun `константы не пустые`() {
        assertTrue(ErrorMessages.AUTH.isNotEmpty())
        assertTrue(ErrorMessages.FORBIDDEN.isNotEmpty())
        assertTrue(ErrorMessages.RATE_LIMIT.isNotEmpty())
        assertTrue(ErrorMessages.NETWORK.isNotEmpty())
        assertTrue(ErrorMessages.TIMEOUT.isNotEmpty())
        assertTrue(ErrorMessages.SERVER.isNotEmpty())
        assertTrue(ErrorMessages.IO.isNotEmpty())
        assertTrue(ErrorMessages.EMPTY_AUDIO.isNotEmpty())
        assertTrue(ErrorMessages.ENTER_TEXT.isNotEmpty())
        assertTrue(ErrorMessages.SELECT_VOICE.isNotEmpty())
        assertTrue(ErrorMessages.FOLDER_NOT_CONFIGURED.isNotEmpty())
        assertTrue(ErrorMessages.TEXT_TOO_LONG.isNotEmpty())
        assertTrue(ErrorMessages.UNKNOWN.isNotEmpty())
    }

    @Test
    fun `synthesis с null возвращает UNKNOWN`() {
        val result = ErrorMessages.synthesis(null)
        assertTrue(result.contains(ErrorMessages.UNKNOWN))
        assertTrue(result.startsWith("Ошибка синтеза:"))
    }

    @Test
    fun `synthesis с сообщением возвращает его`() {
        val msg = "Тестовая ошибка"
        val result = ErrorMessages.synthesis(msg)
        assertTrue(result.contains(msg))
        assertTrue(result.startsWith("Ошибка синтеза:"))
    }

    @Test
    fun `io с null возвращает IO`() {
        assertEquals(ErrorMessages.IO, ErrorMessages.io(null))
    }

    @Test
    fun `io с сообщением возвращает его`() {
        val msg = "Диск заполнен"
        assertEquals(msg, ErrorMessages.io(msg))
    }

    @Test
    fun `unknown с исключением возвращает message`() {
        val ex = RuntimeException("Тестовая ошибка")
        assertEquals("Тестовая ошибка", ErrorMessages.unknown(ex))
    }

    @Test
    fun `unknown с исключением без message возвращает simpleName`() {
        val ex = RuntimeException()
        assertEquals("RuntimeException", ErrorMessages.unknown(ex))
    }
}

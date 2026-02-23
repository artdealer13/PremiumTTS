package com.example.premiumtts.util

import android.app.NotificationManager
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Критичные тесты для NotificationHelper - проверка уведомлений
 */
@RunWith(AndroidJUnit4::class)
class NotificationHelperTest {

    private lateinit var context: Context
    private lateinit var notificationHelper: NotificationHelper

    @Before
    fun setup() {
        context = ApplicationProvider.getApplicationContext()
        notificationHelper = NotificationHelper(context)
    }

    @Test
    fun notificationHelper_должен_создаваться_без_ошибок() {
        assertNotNull("NotificationHelper не должен быть null", notificationHelper)
    }

    @Test
    fun showSynthesisCompleteNotification_должен_работать_без_исключений() {
        try {
            notificationHelper.showSynthesisCompleteNotification("test_file.mp3")
            // Если дошли сюда - тест пройден
            assertTrue(true)
        } catch (e: Exception) {
            fail("Не должно быть исключений при показе уведомления: ${e.message}")
        }
    }

    @Test
    fun showErrorNotification_должен_работать_без_исключений() {
        try {
            notificationHelper.showErrorNotification("Тестовая ошибка")
            // Если дошли сюда - тест пройден
            assertTrue(true)
        } catch (e: Exception) {
            fail("Не должно быть исключений при показе уведомления об ошибке: ${e.message}")
        }
    }

    @Test
    fun notification_channel_должен_быть_создан() {
        val notificationManager = context.getSystemService(Context.NOTIFICATION_SERVICE)
            as NotificationManager

        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
            val channels = notificationManager.notificationChannels
            val hasTTSChannel = channels.any {
                it.id.contains("tts") || it.id.contains("synthesis")
            }
            assertTrue("Должен существовать канал для TTS уведомлений", hasTTSChannel)
        } else {
            // На API < 26 каналов нет — тест просто проверяет, что код не падает
            assertTrue(true)
        }
    }

    @Test
    fun showSynthesisCompleteNotification_должен_принимать_разные_имена_файлов() {
        val testFilenames = listOf(
            "audio.mp3",
            "тест.mp3",
            "test_with_underscore.mp3",
            "test-with-dash.mp3",
            "test123.mp3"
        )

        testFilenames.forEach { filename ->
            try {
                notificationHelper.showSynthesisCompleteNotification(filename)
                assertTrue("Должно работать для файла: $filename", true)
            } catch (e: Exception) {
                fail("Ошибка для файла $filename: ${e.message}")
            }
        }
    }

    @Test
    fun showErrorNotification_должен_принимать_разные_сообщения() {
        val testMessages = listOf(
            "Простая ошибка",
            "Ошибка с цифрами 123",
            "Error with English",
            "Ошибка\nс переносом строки",
            ""
        )

        testMessages.forEach { message ->
            try {
                notificationHelper.showErrorNotification(message)
                assertTrue("Должно работать для сообщения: $message", true)
            } catch (e: Exception) {
                fail("Ошибка для сообщения '$message': ${e.message}")
            }
        }
    }
}

package com.example.premiumtts.data.repository

import com.example.premiumtts.data.api.YandexIAMApi
import com.example.premiumtts.data.api.YandexTTSApi
import com.example.premiumtts.di.AppModule
import com.example.premiumtts.domain.processor.TextProcessor
import com.example.premiumtts.util.ConfigReader
import com.example.premiumtts.util.ErrorMessages
import com.example.premiumtts.util.JwtGenerator
import com.example.premiumtts.util.ServiceAccount
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import androidx.test.ext.junit.runners.AndroidJUnit4
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.Base64
import java.util.concurrent.TimeUnit

/**
 * Интеграционный тест — вызов РЕАЛЬНОГО Yandex SpeechKit API.
 *
 * Требования:
 * - Ключи настроены в local.properties (см. KEYS_SETUP.md)
 * - Build → Rebuild Project после добавления ключей
 * - Эмулятор или устройство с интернетом
 *
 * Запуск: ./gradlew connectedDebugAndroidTest
 * Или: Run 'TTSRepositoryRealApiTest' в Android Studio
 *
 * Тест пропускается, если ключи не настроены (assumeTrue).
 */
@RunWith(AndroidJUnit4::class)
class TTSRepositoryRealApiTest {

    private lateinit var repository: TTSRepository

    @Before
    fun setup() {
        assumeTrue(
            "Ключи API не настроены. Добавьте ключи в local.properties и сделайте Rebuild Project. " +
            "См. KEYS_SETUP.md",
            ConfigReader.isConfigured()
        )
        repository = AppModule.createTTSRepository()
    }

    @Test
    fun synthesizeWithInvalidCredentialsReturnsAuthError() = runBlocking {
        val keyPair = java.security.KeyPairGenerator.getInstance("RSA").apply {
            initialize(2048)
        }.generateKeyPair()
        val pemKey = "-----BEGIN PRIVATE KEY-----\n" +
            Base64.getMimeEncoder(64, "\n".toByteArray()).encodeToString(keyPair.private.encoded) +
            "\n-----END PRIVATE KEY-----"
        val fakeAccount = ServiceAccount(
            id = "fake-sa-id",
            serviceAccountId = "fake-sa@fake.iam.folder.iam.yandex.cloud",
            privateKey = pemKey,
            folderId = "fake-folder-id"
        )
        val okHttp = OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .build()
        val iamRetrofit = Retrofit.Builder()
            .baseUrl("https://iam.api.cloud.yandex.net/")
            .client(okHttp)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
        val ttsRetrofit = Retrofit.Builder()
            .baseUrl("https://tts.api.cloud.yandex.net/")
            .client(okHttp)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
        val repoWithInvalidKey = TTSRepository(
            iamApi = iamRetrofit.create(YandexIAMApi::class.java),
            ttsApi = ttsRetrofit.create(YandexTTSApi::class.java),
            jwtGenerator = JwtGenerator(fakeAccount)
        )
        val result = repoWithInvalidKey.synthesize(
            text = "Тест",
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue("Ожидается failure при неверных ключах", result.isFailure)
        val msg = result.exceptionOrNull()?.message ?: ""
        assertTrue(
            "Сообщение должно содержать AUTH: $msg",
            msg.contains(ErrorMessages.AUTH)
        )
    }

    @Test
    fun synthesizeWithTextNearApiLimitReturnsAudio() = runBlocking {
        val text = "Привет. ".repeat(500).take(TextProcessor.DEFAULT_MAX_LENGTH)
        val result = repository.synthesize(
            text = text,
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue(
            "Текст ~4000 символов должен обрабатываться: ${result.exceptionOrNull()?.message}",
            result.isSuccess
        )
        assertTrue("Аудио не пустое", (result.getOrNull()?.size ?: 0) > 100)
    }

    @Test
    fun synthesizeWithVeryLongTextReturnsError() = runBlocking {
        val text = "А".repeat(50_001)
        val result = repository.synthesize(
            text = text,
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue("Очень длинный текст должен вернуть failure или API 400", result.isFailure)
    }

    @Test
    fun synthesizeWithShortTimeoutReturnsTimeoutError() = runBlocking {
        val shortTimeoutClient = OkHttpClient.Builder()
            .connectTimeout(1, TimeUnit.MILLISECONDS)
            .readTimeout(1, TimeUnit.MILLISECONDS)
            .writeTimeout(1, TimeUnit.MILLISECONDS)
            .build()
        val iamRetrofit = Retrofit.Builder()
            .baseUrl("https://iam.api.cloud.yandex.net/")
            .client(shortTimeoutClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
        val ttsRetrofit = Retrofit.Builder()
            .baseUrl("https://tts.api.cloud.yandex.net/")
            .client(shortTimeoutClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
        val repoWithShortTimeout = TTSRepository(
            iamApi = iamRetrofit.create(YandexIAMApi::class.java),
            ttsApi = ttsRetrofit.create(YandexTTSApi::class.java),
            jwtGenerator = AppModule.jwtGenerator
        )
        val result = repoWithShortTimeout.synthesize(
            text = "Тест",
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue("Короткий таймаут должен привести к failure", result.isFailure)
        val msg = result.exceptionOrNull()?.message ?: ""
        val isTimeoutOrNetwork = msg.contains(ErrorMessages.TIMEOUT) ||
            msg.contains(ErrorMessages.NETWORK) ||
            msg.lowercase().contains("timeout") ||
            msg.lowercase().contains("failed to connect") ||
            msg.contains("after ")
        assertTrue(
            "Ожидается TIMEOUT или сетевая ошибка: $msg",
            isTimeoutOrNetwork
        )
    }

    @Test
    fun synthesizeCallsRealApiAndReturnsAudio() = runBlocking {
        val result = repository.synthesize(
            text = "Привет, это тест синтеза речи.",
            voice = "jane",
            language = "ru-RU"
        )

        assertTrue(
            "API должен вернуть успех. Ошибка: ${result.exceptionOrNull()?.message}",
            result.isSuccess
        )

        val audioData = result.getOrNull()
        assertNotNull("Аудио данные не должны быть null", audioData)
        assertTrue(
            "Аудио должно содержать данные (MP3)",
            audioData!!.size > 100
        )

        // MP3 файл начинается с ID3 или 0xFF 0xFB (frame sync)
        val hasMp3Header = (audioData.size >= 3 && audioData[0] == 0xFF.toByte() && (audioData[1].toInt() and 0xE0) == 0xE0) ||
            (audioData.size >= 10 && audioData[0] == 0x49.toByte() && audioData[1] == 0x44.toByte() && audioData[2] == 0x33.toByte())
        assertTrue("Данные должны быть в формате MP3", hasMp3Header)
    }

    @Test
    fun synthesizeWithEnglishText() = runBlocking {
        assumeTrue("Ключи не настроены", ConfigReader.isConfigured())
        repository = AppModule.createTTSRepository()

        val result = repository.synthesize(
            text = "Hello, this is a test.",
            voice = "john",
            language = "en-US"
        )

        assertTrue("API должен вернуть успех", result.isSuccess)
        assertTrue("Аудио не пустое", (result.getOrNull()?.size ?: 0) > 100)
    }
}

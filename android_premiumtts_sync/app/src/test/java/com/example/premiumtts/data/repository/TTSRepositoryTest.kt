package com.example.premiumtts.data.repository

import android.util.Log
import com.example.premiumtts.data.api.IamTokenResponse
import com.example.premiumtts.data.api.YandexIAMApi
import com.example.premiumtts.data.api.YandexTTSApi
import com.example.premiumtts.util.ErrorMessages
import com.example.premiumtts.util.JwtGenerator
import com.example.premiumtts.util.ServiceAccount
import io.mockk.coEvery
import io.mockk.every
import io.mockk.mockk
import io.mockk.mockkStatic
import io.mockk.unmockkStatic
import kotlinx.coroutines.test.runTest
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.*
import org.junit.Before
import org.junit.After
import org.junit.Test
import retrofit2.Response

/**
 * Тесты для TTSRepository — валидация входных данных, логика ошибок и API.
 * API мокаются, проверяется бизнес-логика и обработка ответов.
 */
class TTSRepositoryTest {

    private lateinit var iamApi: YandexIAMApi
    private lateinit var ttsApi: YandexTTSApi
    private lateinit var jwtGenerator: JwtGenerator
    private lateinit var repository: TTSRepository

    private val validServiceAccount = ServiceAccount(
        id = "test-id",
        serviceAccountId = "test-sa-id",
        privateKey = "test-key",
        folderId = "b1g1234567890"
    )

    @Before
    fun setup() {
        mockkStatic(Log::class)
        every { Log.d(any(), any()) } returns 0
        every { Log.e(any(), any<String>()) } returns 0
        every { Log.e(any(), any<String>(), any<Throwable>()) } returns 0
        
        iamApi = mockk(relaxed = true)
        ttsApi = mockk(relaxed = true)
        jwtGenerator = mockk()
        every { jwtGenerator.serviceAccount } returns validServiceAccount
    }

    @After
    fun tearDown() {
        unmockkStatic(Log::class)
    }

    @Test
    fun `synthesize успешно возвращает аудио данные`() = runTest {
        coEvery { jwtGenerator.generateJWT() } returns "fake-jwt-token"
        coEvery { iamApi.getIamToken(any()) } returns IamTokenResponse("iam-token-123", "2025-12-31T00:00:00Z")
        val audioData = byteArrayOf(1, 2, 3, 4, 5)
        val responseBody = audioData.toResponseBody("audio/mpeg".toMediaTypeOrNull())
        coEvery {
            ttsApi.synthesize(
                token = any(),
                text = any(),
                language = any(),
                voice = any(),
                format = any(),
                sampleRate = any(),
                folderId = any()
            )
        } returns Response.success(responseBody)

        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )

        assertTrue(result.isSuccess)
        assertArrayEquals(audioData, result.getOrNull())
    }

    @Test
    fun `synthesize при 401 возвращает AUTH ошибку`() = runTest {
        coEvery { jwtGenerator.generateJWT() } returns "fake-jwt"
        coEvery { iamApi.getIamToken(any()) } returns IamTokenResponse("token", "2025-12-31T00:00:00Z")
        coEvery {
            ttsApi.synthesize(any(), any(), any(), any(), any(), any(), any())
        } returns Response.error(401, byteArrayOf().toResponseBody(null))

        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )

        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.AUTH, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize при 403 возвращает FORBIDDEN ошибку`() = runTest {
        coEvery { jwtGenerator.generateJWT() } returns "fake-jwt"
        coEvery { iamApi.getIamToken(any()) } returns IamTokenResponse("token", "2025-12-31T00:00:00Z")
        coEvery {
            ttsApi.synthesize(any(), any(), any(), any(), any(), any(), any())
        } returns Response.error(403, byteArrayOf().toResponseBody(null))

        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )

        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.FORBIDDEN, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize при 429 возвращает RATE_LIMIT ошибку`() = runTest {
        coEvery { jwtGenerator.generateJWT() } returns "fake-jwt"
        coEvery { iamApi.getIamToken(any()) } returns IamTokenResponse("token", "2025-12-31T00:00:00Z")
        coEvery {
            ttsApi.synthesize(any(), any(), any(), any(), any(), any(), any())
        } returns Response.error(429, byteArrayOf().toResponseBody(null))

        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )

        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.RATE_LIMIT, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize с пустым текстом возвращает failure с ENTER_TEXT`() = runTest {
        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "",
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.ENTER_TEXT, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize с пробелами в тексте возвращает failure`() = runTest {
        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "   ",
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.ENTER_TEXT, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize с пустым голосом возвращает failure с SELECT_VOICE`() = runTest {
        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "",
            language = "ru-RU"
        )
        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.SELECT_VOICE, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize с YOUR_FOLDER_ID возвращает failure с FOLDER_NOT_CONFIGURED`() = runTest {
        every { jwtGenerator.serviceAccount } returns validServiceAccount.copy(folderId = "YOUR_FOLDER_ID")
        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.FOLDER_NOT_CONFIGURED, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize с пустым folderId возвращает failure`() = runTest {
        every { jwtGenerator.serviceAccount } returns validServiceAccount.copy(folderId = "")
        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )
        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.FOLDER_NOT_CONFIGURED, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize при UnknownHostException возвращает NETWORK`() = runTest {
        coEvery { jwtGenerator.generateJWT() } returns "fake-jwt"
        coEvery { iamApi.getIamToken(any()) } returns IamTokenResponse("token", "2025-12-31T00:00:00Z")
        coEvery {
            ttsApi.synthesize(any(), any(), any(), any(), any(), any(), any())
        } throws UnknownHostException("No internet")

        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )

        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.NETWORK, result.exceptionOrNull()?.message)
    }

    @Test
    fun `synthesize при SocketTimeoutException возвращает TIMEOUT`() = runTest {
        coEvery { jwtGenerator.generateJWT() } returns "fake-jwt"
        coEvery { iamApi.getIamToken(any()) } returns IamTokenResponse("token", "2025-12-31T00:00:00Z")
        coEvery {
            ttsApi.synthesize(any(), any(), any(), any(), any(), any(), any())
        } throws SocketTimeoutException("timeout")

        repository = TTSRepository(iamApi, ttsApi, jwtGenerator)
        val result = repository.synthesize(
            text = "Привет",
            voice = "jane",
            language = "ru-RU"
        )

        assertTrue(result.isFailure)
        assertEquals(ErrorMessages.TIMEOUT, result.exceptionOrNull()?.message)
    }
}

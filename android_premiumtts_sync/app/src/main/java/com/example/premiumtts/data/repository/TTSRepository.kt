package com.example.premiumtts.data.repository

import android.util.Log
import com.example.premiumtts.data.api.IamTokenRequest
import com.example.premiumtts.data.api.YandexIAMApi
import com.example.premiumtts.data.api.YandexTTSApi
import com.example.premiumtts.util.ErrorMessages
import com.example.premiumtts.util.JwtGenerator
import kotlinx.coroutines.delay
import java.io.IOException
import retrofit2.HttpException

class TTSRepository(
    private val iamApi: YandexIAMApi,
    private val ttsApi: YandexTTSApi,
    private val jwtGenerator: JwtGenerator
) {
    @Volatile
    private var cachedToken: String? = null
    @Volatile
    private var tokenExpires: Long = 0

    private companion object {
        const val MAX_RETRIES = 2
        const val RETRY_DELAY_MS = 1000L
    }

    /**
     * Синтезирует речь из текста. Повторяет запрос при временных ошибках (5xx, таймаут).
     */
    suspend fun synthesize(
        text: String,
        voice: String,
        language: String,
        format: String = "mp3",
        sampleRate: String = "48000"
    ): Result<ByteArray> {
        if (text.isBlank()) return Result.failure(IllegalArgumentException(ErrorMessages.ENTER_TEXT))
        if (voice.isBlank()) return Result.failure(IllegalArgumentException(ErrorMessages.SELECT_VOICE))

        val folderId = jwtGenerator.serviceAccount.folderId
        if (folderId.isBlank() || folderId == "YOUR_FOLDER_ID") {
            return Result.failure(IllegalArgumentException(ErrorMessages.FOLDER_NOT_CONFIGURED))
        }

        return try {
            Log.d("TTSRepository", "synthesize: получение IAM токена...")
            val token = getIamToken()
            Log.d("TTSRepository", "synthesize: IAM токен получен, вызов TTS API...")
            if (token.isBlank()) return Result.failure(IOException("Пустой IAM токен"))

            var lastError: IOException? = null
            repeat(MAX_RETRIES + 1) { attempt ->
                try {
                    if (attempt > 0) {
                        Log.d("TTSRepository", "synthesize: повтор ${attempt + 1}/${MAX_RETRIES + 1}")
                        delay(RETRY_DELAY_MS * attempt)
                    }
                    val response = ttsApi.synthesize(
                        token = "Bearer $token",
                        text = text,
                        language = language,
                        voice = voice,
                        format = format,
                        sampleRate = sampleRate,
                        folderId = folderId
                    )

                    if (response.isSuccessful) {
                        val body = response.body() ?: return Result.failure(IOException("Пустой ответ от сервера"))
                        val audioData = body.byteStream().use { it.readBytes() }
                        Log.d("TTSRepository", "synthesize: успех, получено ${audioData.size} байт")
                        if (audioData.isEmpty()) return Result.failure(IOException("Получены пустые аудио данные"))
                        return Result.success(audioData)
                    }

                    val code = response.code()
                    val errorBody = response.errorBody()?.string() ?: ""
                    lastError = IOException("HTTP $code: $errorBody")
                    Log.e("TTSRepository", "synthesize: HTTP $code: $errorBody")

                    if (code in 500..599 && attempt < MAX_RETRIES) {
                        // retry on 5xx
                    } else {
                        val msg = when (code) {
                            401 -> ErrorMessages.AUTH
                            403 -> ErrorMessages.FORBIDDEN
                            429 -> ErrorMessages.RATE_LIMIT
                            else -> lastError!!.message ?: ErrorMessages.synthesis(null)
                        }
                        return Result.failure(IOException(msg, lastError))
                    }
                } catch (e: java.net.SocketTimeoutException) {
                    lastError = IOException(ErrorMessages.TIMEOUT, e)
                    Log.e("TTSRepository", "synthesize: таймаут, попытка ${attempt + 1}/${MAX_RETRIES + 1}", e)
                    if (attempt >= MAX_RETRIES) {
                        return Result.failure(IOException(ErrorMessages.TIMEOUT, e))
                    }
                }
            }
            Result.failure(lastError ?: IOException(ErrorMessages.synthesis(null)))
        } catch (e: retrofit2.HttpException) {
            Log.e("TTSRepository", "synthesize: HttpException ${e.code()}", e)
            val msg = when (e.code()) {
                401 -> ErrorMessages.AUTH
                403 -> ErrorMessages.FORBIDDEN
                429 -> ErrorMessages.RATE_LIMIT
                500, 502, 503 -> ErrorMessages.SERVER
                else -> "HTTP ${e.code()}: ${e.message}"
            }
            Result.failure(IOException(msg, e))
        } catch (e: java.net.SocketTimeoutException) {
            Log.e("TTSRepository", "synthesize: SocketTimeoutException", e)
            Result.failure(IOException(ErrorMessages.TIMEOUT, e))
        } catch (e: java.net.UnknownHostException) {
            Log.e("TTSRepository", "synthesize: UnknownHostException", e)
            Result.failure(IOException(ErrorMessages.NETWORK, e))
        } catch (e: IOException) {
            Log.e("TTSRepository", "synthesize: IOException", e)
            Result.failure(IOException(ErrorMessages.io(e.message), e))
        } catch (e: Exception) {
            Log.e("TTSRepository", "synthesize: Exception", e)
            Result.failure(IOException(ErrorMessages.unknown(e), e))
        }
    }
    
    /**
     * Предзагрузка IAM токена в фоне. Вызывать при открытии экрана синтеза,
     * чтобы токен был готов к моменту нажатия «Синтезировать».
     */
    suspend fun preloadToken() {
        try {
            getIamToken()
        } catch (e: Exception) {
            Log.w("TTSRepository", "preloadToken: ${e.message}")
        }
    }

    /**
     * Получает IAM токен (с кэшированием).
     * Все исключения перехватываются и оборачиваются в IOException.
     */
    private suspend fun getIamToken(): String {
        val now = System.currentTimeMillis() / 1000
        if (cachedToken != null && now < tokenExpires) {
            Log.d("TTSRepository", "getIamToken: использование кэшированного токена")
            return cachedToken!!
        }
        return try {
            Log.d("TTSRepository", "getIamToken: запрос к IAM API...")
            val jwt = jwtGenerator.generateJWT()
            val response = iamApi.getIamToken(IamTokenRequest(jwt))
            Log.d("TTSRepository", "getIamToken: IAM ответ получен")
            val token = response.iamToken
            if (token.isBlank()) throw IOException("IAM вернул пустой токен")
            cachedToken = token
            tokenExpires = now + (11 * 3600) + (30 * 60)
            token
        } catch (e: retrofit2.HttpException) {
            Log.e("TTSRepository", "getIamToken: HttpException ${e.code()}", e)
            val msg = when (e.code()) {
                401 -> ErrorMessages.AUTH
                403 -> ErrorMessages.FORBIDDEN
                429 -> ErrorMessages.RATE_LIMIT
                else -> "IAM: ${e.code()}"
            }
            throw IOException(msg, e)
        } catch (e: Exception) {
            Log.e("TTSRepository", "getIamToken: Exception", e)
            throw IOException("Ошибка получения токена: ${e.message ?: e.javaClass.simpleName}", e)
        }
    }
}

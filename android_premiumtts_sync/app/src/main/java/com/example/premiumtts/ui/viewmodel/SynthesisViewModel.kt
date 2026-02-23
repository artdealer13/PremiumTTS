package com.example.premiumtts.ui.viewmodel

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.premiumtts.data.local.database.AudioFile
import com.example.premiumtts.data.local.database.AppDatabase
import com.example.premiumtts.data.model.AudioQuality
import com.example.premiumtts.data.model.SynthesisResponse
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.data.repository.TTSRepository
import com.example.premiumtts.domain.processor.TextProcessor
import com.example.premiumtts.util.ErrorMessages
import com.example.premiumtts.util.FileManager
import com.example.premiumtts.util.NotificationHelper
import kotlinx.coroutines.CoroutineExceptionHandler
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed class SynthesisResult {
    object Idle : SynthesisResult()
    object Loading : SynthesisResult()
    data class Success(val response: SynthesisResponse) : SynthesisResult()
    data class Error(val message: String) : SynthesisResult()
}

data class SynthesisUiState(
    val text: String = "",
    val voice: Voice? = null,
    val result: SynthesisResult = SynthesisResult.Idle,
    val isProcessing: Boolean = false,
    val audioQuality: AudioQuality = AudioQuality.MEDIUM,
    val totalChunks: Int = 0,
    val currentChunk: Int = 0,
    val successfulChunks: Int = 0,
    val failedChunks: Int = 0,
    val statusMessage: String = ""
)

class SynthesisViewModel(
    private val context: Context,
    private val ttsRepository: TTSRepository,
    private val fileManager: FileManager,
    private val database: AppDatabase,
    private val notificationHelper: NotificationHelper,
    private val textProcessor: TextProcessor = TextProcessor
) : ViewModel() {

    private val _uiState = MutableStateFlow(SynthesisUiState())
    val uiState: StateFlow<SynthesisUiState> = _uiState.asStateFlow()

    fun setVoice(voice: Voice) {
        _uiState.value = _uiState.value.copy(voice = voice)
    }

    fun setText(text: String) {
        _uiState.value = _uiState.value.copy(text = text)
    }

    fun synthesize() {
        val currentState = _uiState.value
        val text = currentState.text.trim()
        val voice = currentState.voice

        if (text.isEmpty()) {
            _uiState.value = currentState.copy(result = SynthesisResult.Error(ErrorMessages.ENTER_TEXT))
            return
        }
        if (text.length > TextProcessor.MAX_TOTAL_LENGTH) {
            _uiState.value = currentState.copy(result = SynthesisResult.Error(ErrorMessages.TEXT_TOO_LONG))
            return
        }
        if (voice == null) {
            _uiState.value = currentState.copy(result = SynthesisResult.Error(ErrorMessages.SELECT_VOICE))
            return
        }

        val exceptionHandler = CoroutineExceptionHandler { _, throwable ->
            _uiState.value = _uiState.value.copy(
                isProcessing = false,
                result = SynthesisResult.Error(ErrorMessages.unknown(throwable)),
                statusMessage = "Синтез завершился с ошибкой"
            )
            android.util.Log.e("SynthesisViewModel", "Необработанная ошибка", throwable)
        }

        viewModelScope.launch(exceptionHandler) {
            _uiState.value = currentState.copy(
                isProcessing = true,
                result = SynthesisResult.Loading,
                totalChunks = 0,
                currentChunk = 0,
                successfulChunks = 0,
                failedChunks = 0,
                statusMessage = "Подготовка текста..."
            )

            try {
                val textChunks = textProcessor.splitText(text)
                val audioChunks = mutableListOf<ByteArray>()

                _uiState.value = _uiState.value.copy(
                    totalChunks = textChunks.size,
                    statusMessage = "Обработка чанков..."
                )

                for ((index, chunk) in textChunks.withIndex()) {
                    _uiState.value = _uiState.value.copy(
                        currentChunk = index + 1,
                        statusMessage = "Чанк ${index + 1}/${textChunks.size}"
                    )

                    val result = ttsRepository.synthesize(
                        text = chunk,
                        voice = voice.id,
                        language = voice.language,
                        format = "mp3",
                        sampleRate = "48000"
                    )

                    result.fold(
                        onSuccess = { audioData ->
                            audioChunks.add(audioData)
                            _uiState.value = _uiState.value.copy(
                                successfulChunks = _uiState.value.successfulChunks + 1
                            )
                        },
                        onFailure = { error ->
                            val msg = when {
                                error.message?.contains("401") == true -> ErrorMessages.AUTH
                                error.message?.contains("403") == true -> ErrorMessages.FORBIDDEN
                                error.message?.contains("429") == true -> ErrorMessages.RATE_LIMIT
                                error.message?.contains("network", ignoreCase = true) == true -> ErrorMessages.NETWORK
                                error.message?.contains("timeout", ignoreCase = true) == true -> ErrorMessages.TIMEOUT
                                else -> ErrorMessages.synthesis(error.message)
                            }

                            _uiState.value = _uiState.value.copy(
                                failedChunks = _uiState.value.failedChunks + 1
                            )

                            if (msg == ErrorMessages.AUTH || msg == ErrorMessages.FORBIDDEN) {
                                _uiState.value = _uiState.value.copy(
                                    isProcessing = false,
                                    result = SynthesisResult.Error(msg),
                                    statusMessage = "Синтез остановлен: ошибка авторизации"
                                )
                                return@launch
                            }

                            android.util.Log.w("SynthesisViewModel", "Чанк ${index + 1} пропущен: $msg")
                        }
                    )
                }

                if (audioChunks.isEmpty()) {
                    _uiState.value = _uiState.value.copy(
                        isProcessing = false,
                        result = SynthesisResult.Error("Не удалось обработать ни одного чанка. Проверьте API/сеть и попробуйте снова."),
                        statusMessage = "0/${textChunks.size} чанков обработано"
                    )
                    return@launch
                }

                val finalAudioData = if (audioChunks.size == 1) {
                    audioChunks[0]
                } else {
                    audioChunks.reduce { acc, chunk -> acc + chunk }
                }

                if (finalAudioData.isEmpty()) {
                    _uiState.value = _uiState.value.copy(
                        isProcessing = false,
                        result = SynthesisResult.Error(ErrorMessages.EMPTY_AUDIO)
                    )
                    return@launch
                }

                val filename = fileManager.generateAudioFilename(voice.id, "mp3")
                val file = fileManager.saveAudio(filename, finalAudioData)

                try {
                    val audioFile = AudioFile(
                        filename = filename,
                        filePath = file.absolutePath,
                        size = finalAudioData.size.toLong(),
                        voice = voice.id,
                        language = voice.language,
                        text = text
                    )
                    database.audioFileDao().insertAudioFile(audioFile)
                } catch (dbError: Exception) {
                    android.util.Log.e("SynthesisViewModel", "Ошибка сохранения в БД: ${dbError.message}")
                }

                val response = SynthesisResponse(
                    audioData = finalAudioData,
                    filename = filename,
                    filePath = file.absolutePath
                )

                val successCount = _uiState.value.successfulChunks
                val failedCount = _uiState.value.failedChunks
                val finalStatus = if (failedCount > 0) {
                    "Готово с пропусками: $successCount успешно, $failedCount с ошибкой"
                } else {
                    "Готово: обработаны все $successCount чанков"
                }

                _uiState.value = _uiState.value.copy(
                    isProcessing = false,
                    result = SynthesisResult.Success(response),
                    statusMessage = finalStatus
                )

            } catch (e: Exception) {
                val msg = when (e) {
                    is java.net.UnknownHostException -> ErrorMessages.NETWORK
                    is java.net.SocketTimeoutException -> ErrorMessages.TIMEOUT
                    is java.io.IOException -> ErrorMessages.io(e.message)
                    else -> ErrorMessages.unknown(e)
                }
                _uiState.value = _uiState.value.copy(
                    isProcessing = false,
                    result = SynthesisResult.Error(msg),
                    statusMessage = "Синтез завершился с ошибкой"
                )
                android.util.Log.e("SynthesisViewModel", "Ошибка синтеза", e)
            } finally {
                if (_uiState.value.isProcessing) {
                    _uiState.value = _uiState.value.copy(isProcessing = false)
                }
            }
        }
    }

    fun resetResult() {
        _uiState.value = _uiState.value.copy(result = SynthesisResult.Idle)
    }

    fun setAudioQuality(quality: AudioQuality) {
        _uiState.value = _uiState.value.copy(audioQuality = quality)
    }

    fun exportAudioFile(filename: String) {
        fileManager.getAudioFile(filename)?.let { file ->
            fileManager.shareAudioFile(file)
        }
    }
}

package com.example.premiumtts.ui.viewmodel

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.data.repository.TTSRepository
import com.example.premiumtts.domain.processor.TextProcessor
import com.example.premiumtts.util.ErrorMessages
import com.example.premiumtts.util.FileManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class TextReaderUiState(
    val fullText: String = "",
    val currentSentenceIndex: Int = -1,
    val isPlaying: Boolean = false,
    val isLoading: Boolean = false,
    val error: String? = null,
    val selectedVoice: Voice? = null,
    val sentences: List<String> = emptyList()
)

/**
 * ViewModel для читалки текста с подсветкой (Text Reader)
 * Простая версия для демонстрации концепта синхронного чтения
 */
class TextReaderViewModel(
    private val context: Context,
    private val ttsRepository: TTSRepository,
    private val fileManager: FileManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(TextReaderUiState())
    val uiState: StateFlow<TextReaderUiState> = _uiState.asStateFlow()

    /**
     * Загрузить текст для чтения
     */
    fun loadText(text: String) {
        if (text.isBlank()) return
        
        // Разбиваем текст на предложения для подсветки
        val sentences = text.split(Regex("[.!?]+\\s+"))
            .map { it.trim() }
            .filter { it.isNotEmpty() }
        
        _uiState.value = _uiState.value.copy(
            fullText = text,
            sentences = sentences,
            currentSentenceIndex = -1
        )
    }

    /**
     * Установить голос для озвучки
     */
    fun setVoice(voice: Voice) {
        _uiState.value = _uiState.value.copy(selectedVoice = voice)
    }

    /**
     * Начать чтение текста с подсветкой
     */
    fun startReading() {
        val state = _uiState.value
        
        if (state.fullText.isBlank()) {
            _uiState.value = state.copy(error = "Загрузите текст для чтения")
            return
        }
        
        if (state.selectedVoice == null) {
            _uiState.value = state.copy(error = ErrorMessages.SELECT_VOICE)
            return
        }

        _uiState.value = state.copy(
            isPlaying = true,
            currentSentenceIndex = 0,
            error = null
        )

        viewModelScope.launch {
            try {
                // Простая симуляция чтения: подсвечиваем предложения с задержкой
                // В реальном приложении здесь будет синхронизация с аудио
                for (i in state.sentences.indices) {
                    if (!_uiState.value.isPlaying) break
                    
                    _uiState.value = _uiState.value.copy(currentSentenceIndex = i)
                    
                    // Задержка пропорциональна длине предложения (симуляция)
                    val sentence = state.sentences[i]
                    val wordsCount = sentence.split(" ").size
                    val delayMs = (wordsCount * 400L).coerceAtMost(5000L) // ~2.5 слова/сек
                    
                    delay(delayMs)
                }
                
                // Завершение чтения
                _uiState.value = _uiState.value.copy(
                    isPlaying = false,
                    currentSentenceIndex = -1
                )
                
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isPlaying = false,
                    error = "Ошибка при чтении: ${e.message}"
                )
            }
        }
    }

    /**
     * Остановить чтение
     */
    fun stopReading() {
        _uiState.value = _uiState.value.copy(
            isPlaying = false,
            currentSentenceIndex = -1
        )
    }

    /**
     * Сбросить ошибку
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
}

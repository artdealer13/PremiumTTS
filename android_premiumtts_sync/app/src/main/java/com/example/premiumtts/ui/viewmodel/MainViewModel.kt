package com.example.premiumtts.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.domain.detector.LanguageDetector
import com.example.premiumtts.domain.manager.VoiceManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class MainUiState(
    val selectedLanguage: String = "ru-RU",
    val voices: List<Voice> = emptyList(),
    val selectedVoice: Voice? = null,
    val isLoading: Boolean = false
)

class MainViewModel(
    private val voiceManager: VoiceManager = VoiceManager(),
    private val languageDetector: LanguageDetector = LanguageDetector()
) : ViewModel() {
    
    private val _uiState = MutableStateFlow(MainUiState())
    val uiState: StateFlow<MainUiState> = _uiState.asStateFlow()
    
    init {
        loadVoices("ru-RU")
    }
    
    fun selectLanguage(language: String) {
        loadVoices(language)
    }
    
    fun selectVoice(voice: Voice) {
        _uiState.value = _uiState.value.copy(selectedVoice = voice)
    }
    
    fun detectLanguageFromText(text: String) {
        viewModelScope.launch {
            val language = languageDetector.detectTextLanguage(text)
            loadVoices(language)
        }
    }
    
    private fun loadVoices(language: String) {
        viewModelScope.launch {
            val voices = voiceManager.getVoicesForLanguage(language)
            _uiState.value = _uiState.value.copy(
                selectedLanguage = language,
                voices = voices,
                selectedVoice = voices.firstOrNull()
            )
        }
    }
}

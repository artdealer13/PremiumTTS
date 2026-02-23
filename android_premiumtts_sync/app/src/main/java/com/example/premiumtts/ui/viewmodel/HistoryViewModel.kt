package com.example.premiumtts.ui.viewmodel

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.premiumtts.data.local.database.AudioFile
import com.example.premiumtts.data.local.database.AppDatabase
import com.example.premiumtts.util.FileManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import java.io.File

// Модель для UI (на основе Room Entity)
data class AudioFileInfo(
    val id: Long = 0,
    val filename: String,
    val filePath: String,
    val size: Long,
    val voice: String,
    val language: String,
    val text: String? = null,
    val createdAt: Long
) {
    companion object {
        fun fromEntity(entity: AudioFile): AudioFileInfo {
            return AudioFileInfo(
                id = entity.id,
                filename = entity.filename,
                filePath = entity.filePath,
                size = entity.size,
                voice = entity.voice,
                language = entity.language,
                text = entity.text,
                createdAt = entity.createdAt
            )
        }
    }
}

data class HistoryUiState(
    val audioFiles: List<AudioFileInfo> = emptyList(),
    val isLoading: Boolean = false,
    val error: String? = null
)

class HistoryViewModel(
    private val context: Context,
    private val database: AppDatabase,
    private val fileManager: FileManager
) : ViewModel() {
    
    private val _uiState = MutableStateFlow(HistoryUiState())
    val uiState: StateFlow<HistoryUiState> = _uiState.asStateFlow()
    
    init {
        loadHistory()
        // Подписываемся на изменения в БД
        viewModelScope.launch {
            database.audioFileDao().getAllAudioFiles()
                .map { entities ->
                    entities.map { AudioFileInfo.fromEntity(it) }
                }
                .collect { audioFiles ->
                    _uiState.value = _uiState.value.copy(
                        audioFiles = audioFiles,
                        isLoading = false,
                        error = null
                    )
                }
        }
    }
    
    fun loadHistory() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            
            try {
                // Данные загружаются автоматически через Flow из Room
                // Дополнительно синхронизируем с файловой системой
                syncWithFileSystem()
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    error = "Ошибка загрузки истории: ${getErrorMessage(e)}"
                )
                android.util.Log.e("HistoryViewModel", "Ошибка загрузки истории", e)
            }
        }
    }
    
    private suspend fun syncWithFileSystem() {
        try {
            val files = fileManager.getAudioFiles()
            // Получаем текущий список из БД (первое значение из Flow)
            val dbAudioFiles = database.audioFileDao().getAllAudioFiles()
                .first()
            
            val dbFilenames = dbAudioFiles.map { it.filename }.toSet()
            
            // Добавляем файлы, которых нет в БД (двойная проверка — защита от дубликатов и гонок)
            files.forEach { file ->
                if (file.name !in dbFilenames) {
                    val existing = database.audioFileDao().getAudioFileByFilename(file.name)
                    if (existing == null) {
                        val (voice, language) = extractVoiceAndLanguage(file.name)
                        val audioFile = AudioFile(
                            filename = file.name,
                            filePath = file.absolutePath,
                            size = file.length(),
                            voice = voice,
                            language = language,
                            createdAt = file.lastModified()
                        )
                        database.audioFileDao().insertAudioFile(audioFile)
                    }
                }
            }
        } catch (e: Exception) {
            android.util.Log.e("HistoryViewModel", "Ошибка синхронизации с файловой системой", e)
        }
    }
    
    fun deleteFile(audioFile: AudioFileInfo) {
        viewModelScope.launch {
            try {
                // Удаляем из БД
                if (audioFile.id > 0) {
                    database.audioFileDao().deleteAudioFileById(audioFile.id)
                } else {
                    database.audioFileDao().deleteAudioFileByFilename(audioFile.filename)
                }
                
                // Удаляем файл с диска
                val deleted = fileManager.deleteAudioFile(audioFile.filename)
                if (!deleted) {
                    android.util.Log.w("HistoryViewModel", "Не удалось удалить файл: ${audioFile.filename}")
                }
                
                _uiState.value = _uiState.value.copy(error = null)
            } catch (e: Exception) {
                val errorMessage = when (e) {
                    is java.io.IOException -> "Ошибка удаления файла: ${e.message}"
                    else -> "Ошибка удаления: ${getErrorMessage(e)}"
                }
                _uiState.value = _uiState.value.copy(error = errorMessage)
                android.util.Log.e("HistoryViewModel", "Ошибка удаления", e)
            }
        }
    }
    
    private fun getErrorMessage(e: Exception): String {
        return when (e) {
            is java.net.UnknownHostException -> "Ошибка сети"
            is java.io.IOException -> "Ошибка ввода-вывода"
            else -> e.message ?: "Неизвестная ошибка"
        }
    }
    
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
    
    /**
     * Поделиться / экспортировать аудио файл (открывает Share Sheet)
     */
    fun exportAudioFile(filename: String) {
        fileManager.getAudioFile(filename)?.let { file ->
            fileManager.shareAudioFile(file)
        }
    }
    
    /**
     * Извлекает голос и язык из имени файла
     * Формат: tts_voice_timestamp.mp3
     */
    private fun extractVoiceAndLanguage(filename: String): Pair<String, String> {
        // Формат: tts_voice_timestamp.mp3
        val parts = filename.removeSuffix(".mp3").removeSuffix(".ogg").removeSuffix(".wav")
            .split("_")
        
        if (parts.size >= 2 && parts[0] == "tts") {
            val voice = parts[1]
            val language = when (voice) {
                "oksana", "jane", "omazh", "zahar", "ermil", "filipp", "alena" -> "ru-RU"
                "amira", "john" -> "en-US"
                else -> "ru-RU"
            }
            return Pair(voice, language)
        }
        
        return Pair("unknown", "ru-RU")
    }
}

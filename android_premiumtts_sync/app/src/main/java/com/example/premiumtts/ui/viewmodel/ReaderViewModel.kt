package com.example.premiumtts.ui.viewmodel

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.premiumtts.data.local.database.AppDatabase
import com.example.premiumtts.data.local.preferences.AppPreferences
import com.example.premiumtts.data.model.Book
import com.example.premiumtts.data.model.TextSegment
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.data.repository.TTSRepository
import com.example.premiumtts.domain.parser.BookParserManager
import com.example.premiumtts.domain.processor.TextSegmenter
import com.example.premiumtts.util.AudioPlayer
import com.example.premiumtts.util.ErrorMessages
import com.example.premiumtts.util.FileManager
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import timber.log.Timber
import java.io.File

/**
 * ViewModel для экрана читалки с TTS и подсветкой текста
 */
class ReaderViewModel(
    private val context: Context,
    private val database: AppDatabase,
    private val ttsRepository: TTSRepository,
    private val fileManager: FileManager,
    private val audioPlayer: AudioPlayer,
    private val appPreferences: AppPreferences
) : ViewModel() {

    private companion object {
        const val SEEK_DELTA_MS = 10_000
    }

    private val bookParser = BookParserManager()

    private val _uiState = MutableStateFlow(ReaderUiState())
    val uiState: StateFlow<ReaderUiState> = _uiState.asStateFlow()

    // true когда нужно продолжать автопроигрывание (сброс при Stop/Navigate)
    @Volatile private var isAutoPlaying = false
    // последний сохранённый временный файл — удаляем при переходе к следующему
    private var lastTempFile: File? = null
    private var prefetchedAudio: PrefetchedAudio? = null
    private var prefetchJob: Job? = null
    private var preferredVoiceId: String? = null

    init {
        viewModelScope.launch {
            appPreferences.defaultVoice.collect { voiceId ->
                preferredVoiceId = voiceId
            }
        }
        viewModelScope.launch {
            appPreferences.readerSpeed.collect { speed ->
                audioPlayer.setPlaybackSpeed(speed)
                _uiState.value = _uiState.value.copy(playbackSpeed = speed)
            }
        }
    }

    fun loadBooks() {
        Timber.d("Loading books from database")
        viewModelScope.launch {
            database.bookDao().getAllBooks().collect { books ->
                Timber.i("Loaded ${books.size} books")
                _uiState.value = _uiState.value.copy(books = books)
            }
        }
    }

    fun importBook(file: File) {
        Timber.d("Importing book: ${file.name}, size: ${file.length()} bytes")
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)

            try {
                val existingBook = database.bookDao().getBookByFilePath(file.absolutePath)
                if (existingBook != null) {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = "Книга уже добавлена"
                    )
                    return@launch
                }

                when (val result = bookParser.parse(file)) {
                    is com.example.premiumtts.domain.parser.BookParseResult.Success -> {
                        val segments = TextSegmenter.segmentText(result.content)
                        val book = Book(
                            title = result.title,
                            author = result.author,
                            filePath = file.absolutePath,
                            format = result.format,
                            totalSentences = segments.size
                        )
                        val bookId = database.bookDao().insertBook(book)
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            currentBook = book.copy(id = bookId),
                            segments = segments,
                            error = null
                        )
                    }
                    is com.example.premiumtts.domain.parser.BookParseResult.Error -> {
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            error = result.message
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    error = "Ошибка импорта: ${e.message}"
                )
            }
        }
    }

    fun openBook(book: Book) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)

            try {
                val file = File(book.filePath)
                if (!file.exists()) {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = "Файл не найден"
                    )
                    return@launch
                }

                when (val result = bookParser.parse(file)) {
                    is com.example.premiumtts.domain.parser.BookParseResult.Success -> {
                        val segments = TextSegmenter.segmentText(result.content)
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            currentBook = book,
                            segments = segments,
                            currentSegmentIndex = book.currentPosition,
                            error = null
                        )
                    }
                    is com.example.premiumtts.domain.parser.BookParseResult.Error -> {
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            error = result.message
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    error = "Ошибка открытия: ${e.message}"
                )
            }
        }
    }

    fun setVoice(voice: Voice) {
        if (_uiState.value.selectedVoice?.id == voice.id) return
        _uiState.value = _uiState.value.copy(selectedVoice = voice)
        viewModelScope.launch {
            appPreferences.setDefaultVoice(voice.id)
        }
        clearPrefetch()
    }

    fun syncVoices(voices: List<Voice>) {
        if (voices.isEmpty()) return
        val current = _uiState.value.selectedVoice
        if (current != null && voices.any { it.id == current.id }) return

        val persisted = preferredVoiceId?.let { saved -> voices.firstOrNull { it.id == saved } }
        setVoice(persisted ?: voices.first())
    }

    fun setPlaybackSpeed(speed: Float) {
        val normalized = when {
            speed < 1.125f -> 1.0f
            speed < 1.375f -> 1.25f
            else -> 1.5f
        }
        audioPlayer.setPlaybackSpeed(normalized)
        _uiState.value = _uiState.value.copy(playbackSpeed = normalized)
        viewModelScope.launch {
            appPreferences.setReaderSpeed(normalized)
        }
    }

    /**
     * Переключает воспроизведение:
     * - остановлено/на паузе → начать/возобновить
     * - играет → поставить на паузу
     */
    fun togglePlayPause() {
        val state = _uiState.value
        when {
            state.isSynthesizing -> {
                // Нельзя паузить во время синтеза — останавливаем
                stopPlaying()
            }
            state.isPlaying -> {
                audioPlayer.pause()
                isAutoPlaying = false
                _uiState.value = state.copy(isPlaying = false, isPaused = true)
            }
            state.isPaused -> {
                audioPlayer.resume()
                isAutoPlaying = true
                _uiState.value = state.copy(isPlaying = true, isPaused = false)
            }
            else -> {
                // Остановлено — начинаем с текущего сегмента
                isAutoPlaying = true
                synthesizeAndPlay()
            }
        }
    }

    fun seekBackward() {
        val position = audioPlayer.getCurrentPosition()
        val target = (position - SEEK_DELTA_MS).coerceAtLeast(0)
        audioPlayer.seekTo(target)
    }

    fun seekForward() {
        val position = audioPlayer.getCurrentPosition()
        val duration = audioPlayer.getDuration().coerceAtLeast(0)
        val target = (position + SEEK_DELTA_MS).coerceAtMost(duration)
        audioPlayer.seekTo(target)
    }

    fun stopPlaying() {
        isAutoPlaying = false
        audioPlayer.stop()
        lastTempFile?.delete()
        lastTempFile = null
        clearPrefetch()
        _uiState.value = _uiState.value.copy(
            isPlaying = false,
            isPaused = false,
            isSynthesizing = false
        )
    }

    private fun synthesizeAndPlay() {
        val state = _uiState.value
        val voice = state.selectedVoice ?: run {
            _uiState.value = state.copy(error = "Выберите голос для озвучивания")
            return
        }

        if (state.currentSegmentIndex >= state.segments.size) {
            stopPlaying()
            return
        }

        val segment = state.segments[state.currentSegmentIndex]

        viewModelScope.launch {
            val cached = prefetchedAudio
            if (
                cached != null &&
                cached.index == state.currentSegmentIndex &&
                cached.voiceId == voice.id &&
                cached.file.exists()
            ) {
                prefetchedAudio = null
                _uiState.value = _uiState.value.copy(
                    isSynthesizing = false,
                    isPlaying = true,
                    isPaused = false
                )
                playAudioFile(cached.file)
                return@launch
            }

            _uiState.value = _uiState.value.copy(
                isSynthesizing = true,
                isPlaying = true,
                isPaused = false
            )

            try {
                val result = ttsRepository.synthesize(
                    text = segment.text,
                    voice = voice.id,
                    language = voice.language
                )

                if (!isAutoPlaying) {
                    _uiState.value = _uiState.value.copy(
                        isSynthesizing = false,
                        isPlaying = false
                    )
                    return@launch
                }

                result.fold(
                    onSuccess = { audioData ->
                        if (!isAutoPlaying) {
                            _uiState.value = _uiState.value.copy(
                                isSynthesizing = false,
                                isPlaying = false
                            )
                            return@fold
                        }

                        val filename = fileManager.generateAudioFilename(voice.id, "mp3")
                        val audioFile = fileManager.saveAudio(filename, audioData)
                        _uiState.value = _uiState.value.copy(isSynthesizing = false)
                        playAudioFile(audioFile)
                    },
                    onFailure = { error ->
                        _uiState.value = _uiState.value.copy(
                            isPlaying = false,
                            isSynthesizing = false,
                            error = ErrorMessages.synthesis(error.message)
                        )
                    }
                )
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isPlaying = false,
                    isSynthesizing = false,
                    error = ErrorMessages.unknown(e)
                )
            }
        }
    }

    private fun playAudioFile(audioFile: File) {
        lastTempFile?.delete()
        lastTempFile = audioFile

        audioPlayer.playAudio(
            filePath = audioFile.absolutePath,
            onComplete = {
                audioFile.delete()
                if (audioFile == lastTempFile) lastTempFile = null

                if (isAutoPlaying) {
                    viewModelScope.launch { advanceAndPlay() }
                } else {
                    _uiState.value = _uiState.value.copy(isPlaying = false)
                }
            },
            onError = { error ->
                Timber.e(error, "Ошибка воспроизведения сегмента")
                _uiState.value = _uiState.value.copy(
                    isPlaying = false,
                    isSynthesizing = false,
                    error = "Ошибка воспроизведения: ${error.message}"
                )
            }
        )

        if (isAutoPlaying) {
            prefetchNextSegment()
        }
    }

    private fun prefetchNextSegment() {
        val state = _uiState.value
        val voice = state.selectedVoice ?: return
        val nextIndex = state.currentSegmentIndex + 1
        if (!isAutoPlaying || nextIndex >= state.segments.size) return

        val existing = prefetchedAudio
        if (
            existing != null &&
            existing.index == nextIndex &&
            existing.voiceId == voice.id &&
            existing.file.exists()
        ) {
            return
        }

        prefetchJob?.cancel()
        prefetchJob = viewModelScope.launch {
            val nextSegment = state.segments[nextIndex]
            val result = ttsRepository.synthesize(
                text = nextSegment.text,
                voice = voice.id,
                language = voice.language
            )

            result.onSuccess { audioData ->
                if (!isAutoPlaying) return@onSuccess
                val filename = fileManager.generateAudioFilename(voice.id, "mp3")
                val audioFile = fileManager.saveAudio(filename, audioData)
                prefetchedAudio?.file?.delete()
                prefetchedAudio = PrefetchedAudio(nextIndex, voice.id, audioFile)
            }
        }
    }

    private fun clearPrefetch() {
        prefetchJob?.cancel()
        prefetchJob = null
        prefetchedAudio?.file?.delete()
        prefetchedAudio = null
    }

    private suspend fun advanceAndPlay() {
        val state = _uiState.value
        val nextIndex = state.currentSegmentIndex + 1

        if (nextIndex < state.segments.size) {
            _uiState.value = state.copy(currentSegmentIndex = nextIndex)
            state.currentBook?.let { book ->
                database.bookDao().updateReadingPosition(
                    book.id, nextIndex, System.currentTimeMillis()
                )
            }
            synthesizeAndPlay()
        } else {
            isAutoPlaying = false
            _uiState.value = _uiState.value.copy(
                isPlaying = false,
                isSynthesizing = false,
                error = "Книга дочитана"
            )
        }
    }

    fun moveToNextSegment() {
        stopPlaying()
        val state = _uiState.value
        val nextIndex = state.currentSegmentIndex + 1
        if (nextIndex < state.segments.size) {
            _uiState.value = state.copy(
                currentSegmentIndex = nextIndex,
                isPlaying = false,
                isPaused = false,
                isSynthesizing = false
            )
            state.currentBook?.let { book ->
                viewModelScope.launch {
                    database.bookDao().updateReadingPosition(
                        book.id, nextIndex, System.currentTimeMillis()
                    )
                }
            }
        }
    }

    fun moveToPreviousSegment() {
        stopPlaying()
        val state = _uiState.value
        val prevIndex = state.currentSegmentIndex - 1
        if (prevIndex >= 0) {
            _uiState.value = state.copy(
                currentSegmentIndex = prevIndex,
                isPlaying = false,
                isPaused = false,
                isSynthesizing = false
            )
            state.currentBook?.let { book ->
                viewModelScope.launch {
                    database.bookDao().updateReadingPosition(
                        book.id, prevIndex, System.currentTimeMillis()
                    )
                }
            }
        }
    }

    fun jumpToSegment(index: Int) {
        val state = _uiState.value
        if (index !in state.segments.indices) return

        val shouldContinuePlayback = state.isPlaying || state.isPaused || state.isSynthesizing
        stopPlaying()

        _uiState.value = _uiState.value.copy(
            currentSegmentIndex = index,
            isPlaying = false,
            isPaused = false,
            isSynthesizing = false
        )

        state.currentBook?.let { book ->
            viewModelScope.launch {
                database.bookDao().updateReadingPosition(
                    book.id,
                    index,
                    System.currentTimeMillis()
                )
            }
        }

        if (shouldContinuePlayback) {
            isAutoPlaying = true
            synthesizeAndPlay()
        }
    }

    fun startFromSegment(index: Int) {
        val state = _uiState.value
        if (index !in state.segments.indices) return

        stopPlaying()

        _uiState.value = _uiState.value.copy(
            currentSegmentIndex = index,
            isPlaying = false,
            isPaused = false,
            isSynthesizing = false
        )

        state.currentBook?.let { book ->
            viewModelScope.launch {
                database.bookDao().updateReadingPosition(
                    book.id,
                    index,
                    System.currentTimeMillis()
                )
            }
        }

        isAutoPlaying = true
        synthesizeAndPlay()
    }

    fun closeCurrentBook() {
        stopPlaying()
        _uiState.value = _uiState.value.copy(
            currentBook = null,
            segments = emptyList(),
            currentSegmentIndex = 0,
            isPlaying = false,
            isPaused = false,
            isSynthesizing = false
        )
    }

    fun deleteBook(book: Book) {
        viewModelScope.launch {
            database.bookDao().deleteBook(book)
        }
    }

    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }

    override fun onCleared() {
        super.onCleared()
        stopPlaying()
    }
}

private data class PrefetchedAudio(
    val index: Int,
    val voiceId: String,
    val file: File
)

data class ReaderUiState(
    val books: List<Book> = emptyList(),
    val currentBook: Book? = null,
    val segments: List<TextSegment> = emptyList(),
    val currentSegmentIndex: Int = 0,
    val selectedVoice: Voice? = null,
    val isPlaying: Boolean = false,
    val isPaused: Boolean = false,
    val isSynthesizing: Boolean = false,
    val playbackSpeed: Float = 1.0f,
    val isLoading: Boolean = false,
    val error: String? = null
)

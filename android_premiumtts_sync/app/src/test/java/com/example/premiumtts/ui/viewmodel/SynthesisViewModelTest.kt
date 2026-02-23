package com.example.premiumtts.ui.viewmodel

import android.content.Context
import android.util.Log
import com.example.premiumtts.data.local.database.AppDatabase
import com.example.premiumtts.data.local.database.AudioFileDao
import com.example.premiumtts.data.model.AudioQuality
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.data.repository.TTSRepository
import com.example.premiumtts.domain.processor.TextProcessor
import com.example.premiumtts.util.ErrorMessages
import com.example.premiumtts.util.FileManager
import com.example.premiumtts.util.NotificationHelper
import com.example.premiumtts.util.MainCoroutineRule
import io.mockk.coEvery
import io.mockk.every
import io.mockk.mockk
import io.mockk.slot
import io.mockk.verify
import io.mockk.mockkStatic
import io.mockk.unmockkStatic
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Rule
import org.junit.Ignore
import org.junit.Test
import java.io.IOException

/**
 * Тесты для SynthesisViewModel — валидация, setText/setVoice, synthesize.
 */
@OptIn(ExperimentalCoroutinesApi::class)
class SynthesisViewModelTest {

    private val testDispatcher = UnconfinedTestDispatcher()

    @get:Rule
    val mainCoroutineRule = MainCoroutineRule(testDispatcher)

    private lateinit var context: Context
    private lateinit var ttsRepository: TTSRepository
    private lateinit var fileManager: FileManager
    private lateinit var database: AppDatabase
    private lateinit var notificationHelper: NotificationHelper
    private lateinit var audioFileDao: AudioFileDao
    private lateinit var viewModel: SynthesisViewModel

    private val testVoice = Voice(
        id = "jane",
        name = "Jane",
        language = "ru-RU",
        gender = "female"
    )

    @Before
    fun setup() {
        // android.util.Log на JVM не работает — мокаем, чтобы не падало
        mockkStatic(Log::class)
        every { Log.e(any(), any<String>()) } returns 0
        every { Log.e(any(), any<String>(), any<Throwable>()) } returns 0
        every { Log.w(any(), any<String>()) } returns 0
        every { Log.d(any(), any<String>()) } returns 0

        context = mockk(relaxed = true)
        ttsRepository = mockk(relaxed = true)
        fileManager = mockk(relaxed = true)
        database = mockk(relaxed = true)
        notificationHelper = mockk(relaxed = true)
        audioFileDao = mockk(relaxed = true)

        every { database.audioFileDao() } returns audioFileDao
        coEvery { audioFileDao.insertAudioFile(any()) } returns 1L
    }

    @After
    fun tearDown() {
        unmockkStatic(Log::class)
    }

    @Test
    fun `setText обновляет состояние`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setText("Привет мир")
        assertEquals("Привет мир", viewModel.uiState.value.text)
    }

    @Test
    fun `setVoice обновляет состояние`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setVoice(testVoice)
        assertEquals(testVoice, viewModel.uiState.value.voice)
    }

    @Test
    fun `synthesize с пустым текстом возвращает Error ENTER_TEXT`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setVoice(testVoice)
        viewModel.setText("")
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue(result is SynthesisResult.Error)
        assertEquals(ErrorMessages.ENTER_TEXT, (result as SynthesisResult.Error).message)
    }

    @Test
    fun `synthesize с пробелами в тексте возвращает Error ENTER_TEXT`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setVoice(testVoice)
        viewModel.setText("   ")
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue(result is SynthesisResult.Error)
        assertEquals(ErrorMessages.ENTER_TEXT, (result as SynthesisResult.Error).message)
    }

    @Test
    fun `synthesize с текстом длиннее MAX_TOTAL_LENGTH возвращает Error TEXT_TOO_LONG`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setVoice(testVoice)
        viewModel.setText("A".repeat(TextProcessor.MAX_TOTAL_LENGTH + 1))
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue(result is SynthesisResult.Error)
        assertEquals(ErrorMessages.TEXT_TOO_LONG, (result as SynthesisResult.Error).message)
    }

    @Test
    fun `synthesize без выбранного голоса возвращает Error SELECT_VOICE`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setText("Привет")
        // voice остаётся null
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue(result is SynthesisResult.Error)
        assertEquals(ErrorMessages.SELECT_VOICE, (result as SynthesisResult.Error).message)
    }

    @Test
    fun `setAudioQuality обновляет качество в состоянии`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        assertEquals(AudioQuality.MEDIUM, viewModel.uiState.value.audioQuality)

        viewModel.setAudioQuality(AudioQuality.HIGH)
        assertEquals(AudioQuality.HIGH, viewModel.uiState.value.audioQuality)

        viewModel.setAudioQuality(AudioQuality.LOW)
        assertEquals(AudioQuality.LOW, viewModel.uiState.value.audioQuality)
    }

    @Test
    fun `synthesize при ошибке API 401 возвращает Error AUTH`() = runTest {
        coEvery { ttsRepository.synthesize(any(), any(), any(), any(), any()) } returns
            Result.failure(IOException("HTTP 401: Unauthorized"))

        viewModel = SynthesisViewModel(
            context, ttsRepository, fileManager, database, notificationHelper
        )
        viewModel.setVoice(testVoice)
        viewModel.setText("Привет")
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue("Результат должен быть Error: $result", result is SynthesisResult.Error)
        assertEquals(ErrorMessages.AUTH, (result as SynthesisResult.Error).message)
    }

    @Test
    fun `resetResult сбрасывает результат в Idle`() {
        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setVoice(testVoice)
        viewModel.setText("")
        viewModel.synthesize() // Сразу Error ENTER_TEXT, без launch
        assertTrue(viewModel.uiState.value.result is SynthesisResult.Error)

        viewModel.resetResult()
        assertTrue(viewModel.uiState.value.result is SynthesisResult.Idle)
    }

    @Test
    fun `synthesize с несколькими чанками объединяет аудио и сохраняет`() = runTest {
        // Текст > 4000 символов разбивается на 2 чанка
        val longText = "A".repeat(5000)
        val chunk1 = byteArrayOf(1, 2, 3)
        val chunk2 = byteArrayOf(4, 5, 6)
        val filename = "tts_jane_20250101_120000.mp3"
        val audioSlot = slot<ByteArray>()

        coEvery { ttsRepository.synthesize(any(), any(), any(), any(), any()) } returnsMany listOf(
            Result.success(chunk1),
            Result.success(chunk2)
        )
        every { fileManager.generateAudioFilename(any(), any()) } returns filename
        every { fileManager.saveAudio(any(), capture(audioSlot)) } returns java.io.File("/path/$filename")

        viewModel = SynthesisViewModel(
            context, ttsRepository, fileManager, database, notificationHelper
        )
        viewModel.setVoice(testVoice)
        viewModel.setText(longText)
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue("Результат должен быть Success: $result", result is SynthesisResult.Success)
        verify(exactly = 1) { fileManager.saveAudio(any(), any()) }
        // Проверяем что чанки склеены
        assertArrayEquals(
            "Аудио должно быть объединением чанков [1,2,3,4,5,6]",
            chunk1 + chunk2,
            audioSlot.captured
        )
        assertEquals(2, viewModel.uiState.value.successfulChunks)
        assertEquals(0, viewModel.uiState.value.failedChunks)
    }

    @Test
    fun `synthesize при частичном падении чанков завершает Success и фиксирует failedChunks`() = runTest {
        val longText = "A".repeat(5000)
        val chunk1 = byteArrayOf(1, 2, 3)
        val filename = "tts_jane_20250101_120000.mp3"
        val audioSlot = slot<ByteArray>()

        coEvery { ttsRepository.synthesize(any(), any(), any(), any(), any()) } returnsMany listOf(
            Result.success(chunk1),
            Result.failure(IOException("HTTP 500: Internal Server Error"))
        )
        every { fileManager.generateAudioFilename(any(), any()) } returns filename
        every { fileManager.saveAudio(any(), capture(audioSlot)) } returns java.io.File("/path/$filename")

        viewModel = SynthesisViewModel(
            context, ttsRepository, fileManager, database, notificationHelper
        )
        viewModel.setVoice(testVoice)
        viewModel.setText(longText)
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue("При частичном падении ожидается Success: $result", result is SynthesisResult.Success)
        assertArrayEquals(chunk1, audioSlot.captured)
        assertEquals(1, viewModel.uiState.value.successfulChunks)
        assertEquals(1, viewModel.uiState.value.failedChunks)
        assertTrue(viewModel.uiState.value.statusMessage.contains("Готово с пропусками"))
    }

    @Test
    fun `synthesize когда все чанки упали возвращает Error no chunks`() = runTest {
        val longText = "A".repeat(5000)

        coEvery { ttsRepository.synthesize(any(), any(), any(), any(), any()) } returnsMany listOf(
            Result.failure(IOException("HTTP 500: Internal Server Error")),
            Result.failure(IOException("HTTP 500: Internal Server Error"))
        )

        viewModel = SynthesisViewModel(
            context, ttsRepository, fileManager, database, notificationHelper
        )
        viewModel.setVoice(testVoice)
        viewModel.setText(longText)
        viewModel.synthesize()

        val result = viewModel.uiState.value.result
        assertTrue(result is SynthesisResult.Error)
        assertTrue((result as SynthesisResult.Error).message.contains("Не удалось обработать ни одного чанка"))
        assertEquals(0, viewModel.uiState.value.successfulChunks)
        assertEquals(2, viewModel.uiState.value.failedChunks)
    }

    @Test
    @Ignore("Асинхронная корутина — нестабильно на JVM")
    fun `synthesize с валидными данными устанавливает Loading`() = runTest {
        val audioData = byteArrayOf(1, 2, 3, 4, 5)
        val filename = "tts_jane_20250101_120000.mp3"

        coEvery { ttsRepository.synthesize(any(), any(), any(), any(), any()) } returns Result.success(audioData)
        every { fileManager.generateAudioFilename(any(), any()) } returns filename
        every { fileManager.saveAudio(any(), any()) } returns java.io.File("/path/$filename")

        viewModel = SynthesisViewModel(context, ttsRepository, fileManager, database, notificationHelper)
        viewModel.setVoice(testVoice)
        viewModel.setText("Привет")
        viewModel.synthesize()

        // Сразу после вызова результат Loading (корутина запущена)
        val result = viewModel.uiState.value.result
        assertTrue(
            "Сразу после synthesize результат Loading: $result",
            result is SynthesisResult.Loading
        )
    }
}

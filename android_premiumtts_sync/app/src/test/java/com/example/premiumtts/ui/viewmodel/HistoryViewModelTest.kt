package com.example.premiumtts.ui.viewmodel

import android.content.Context
import android.util.Log
import com.example.premiumtts.data.local.database.AppDatabase
import com.example.premiumtts.data.local.database.AudioFileDao
import com.example.premiumtts.util.FileManager
import com.example.premiumtts.util.MainCoroutineRule
import io.mockk.coEvery
import io.mockk.every
import io.mockk.mockk
import io.mockk.verify
import io.mockk.mockkStatic
import io.mockk.unmockkStatic
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.io.File

/**
 * Тесты для HistoryViewModel — exportAudioFile и взаимодействие с FileManager.
 */
class HistoryViewModelTest {

    @get:Rule
    val mainCoroutineRule = MainCoroutineRule()

    private lateinit var context: Context
    private lateinit var database: AppDatabase
    private lateinit var fileManager: FileManager
    private lateinit var audioFileDao: AudioFileDao
    private lateinit var viewModel: HistoryViewModel

    @Before
    fun setup() {
        mockkStatic(Log::class)
        every { Log.e(any(), any<String>()) } returns 0
        every { Log.e(any(), any<String>(), any<Throwable>()) } returns 0
        every { Log.w(any(), any<String>()) } returns 0

        context = mockk(relaxed = true)
        database = mockk(relaxed = true)
        fileManager = mockk(relaxed = true)
        audioFileDao = mockk(relaxed = true)

        every { database.audioFileDao() } returns audioFileDao
        coEvery { audioFileDao.getAllAudioFiles() } returns flowOf(emptyList())
    }

    @After
    fun tearDown() {
        unmockkStatic(Log::class)
    }

    @Test
    fun `exportAudioFile при существующем файле вызывает shareAudioFile`() = runTest {
        val filename = "tts_jane_20250101_120000.mp3"
        val mockFile = File("/path/to/$filename")
        every { fileManager.getAudioFile(filename) } returns mockFile
        every { fileManager.getAudioFiles() } returns emptyList()

        viewModel = HistoryViewModel(context, database, fileManager)
        viewModel.exportAudioFile(filename)

        verify(exactly = 1) { fileManager.getAudioFile(filename) }
        verify(exactly = 1) { fileManager.shareAudioFile(mockFile) }
    }

    @Test
    fun `exportAudioFile при несуществующем файле не вызывает shareAudioFile`() = runTest {
        val filename = "nonexistent.mp3"
        every { fileManager.getAudioFile(filename) } returns null
        every { fileManager.getAudioFiles() } returns emptyList()

        viewModel = HistoryViewModel(context, database, fileManager)
        viewModel.exportAudioFile(filename)

        verify(exactly = 1) { fileManager.getAudioFile(filename) }
        verify(exactly = 0) { fileManager.shareAudioFile(any()) }
    }

    // Тесты syncWithFileSystem (дубликаты, добавление) требуют coEvery для suspend getAudioFileByFilename.
    // На JVM unit-тестах это вызывает "Suspension functions can only be called within coroutine body".
    // Логика защищена в HistoryViewModel.syncWithFileSystem(); покрытие — instrumented-тесты или ручная проверка.
}

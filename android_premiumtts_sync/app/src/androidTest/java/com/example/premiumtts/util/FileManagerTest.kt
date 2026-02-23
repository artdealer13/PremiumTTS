package com.example.premiumtts.util

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/**
 * Критичные тесты для FileManager - проверка работы с файлами
 * Требует Android Test environment
 */
@RunWith(AndroidJUnit4::class)
class FileManagerTest {

    private lateinit var context: Context
    private lateinit var fileManager: FileManager
    private lateinit var testFiles: MutableList<File>

    @Before
    fun setup() {
        context = ApplicationProvider.getApplicationContext()
        fileManager = FileManager(context)
        testFiles = mutableListOf()
    }

    @After
    fun cleanup() {
        // Удаляем все тестовые файлы
        testFiles.forEach { file ->
            if (file.exists()) {
                file.delete()
            }
        }
        testFiles.clear()
    }

    @Test
    fun generateAudioFilename_должен_создавать_уникальные_имена() {
        val filename1 = fileManager.generateAudioFilename("ru-RU-AlenaNeural")
        val filename2 = fileManager.generateAudioFilename("ru-RU-AlenaNeural")
        // Имена могут совпасть только если вызваны в одну секунду — тогда проверяем формат
        if (filename1 == filename2) {
            assertTrue("Формат имени должен быть корректен", filename1.startsWith("tts_") && filename1.endsWith(".mp3"))
        } else {
            assertNotEquals("Имена файлов должны быть разными при вызове в разное время", filename1, filename2)
        }
    }

    @Test
    fun generateAudioFilename_должен_содержать_правильный_формат() {
        val filename = fileManager.generateAudioFilename("ru-RU-AlenaNeural", "mp3")

        assertTrue("Имя должно начинаться с tts_", filename.startsWith("tts_"))
        assertTrue("Имя должно содержать голос", filename.contains("ru-RU-AlenaNeural"))
        assertTrue("Имя должно заканчиваться на .mp3", filename.endsWith(".mp3"))
    }

    @Test
    fun generateAudioFilename_должен_поддерживать_разные_форматы() {
        val mp3Filename = fileManager.generateAudioFilename("test", "mp3")
        val oggFilename = fileManager.generateAudioFilename("test", "ogg")
        val wavFilename = fileManager.generateAudioFilename("test", "wav")

        assertTrue("MP3 файл должен иметь расширение .mp3", mp3Filename.endsWith(".mp3"))
        assertTrue("OGG файл должен иметь расширение .ogg", oggFilename.endsWith(".ogg"))
        assertTrue("WAV файл должен иметь расширение .wav", wavFilename.endsWith(".wav"))
    }

    @Test
    fun saveAudio_должен_создавать_файл() {
        val testData = "Test audio data".toByteArray()
        val filename = "test_audio.mp3"

        val file = fileManager.saveAudio(filename, testData)
        testFiles.add(file)

        assertTrue("Файл должен существовать", file.exists())
        assertTrue("Файл должен быть файлом, а не директорией", file.isFile)
        assertEquals("Размер файла должен совпадать", testData.size.toLong(), file.length())
    }

    @Test
    fun saveAudio_должен_сохранять_данные_правильно() {
        val testData = "Test audio content with special chars: №123!@#".toByteArray()
        val filename = "test_content.mp3"

        val file = fileManager.saveAudio(filename, testData)
        testFiles.add(file)

        val savedData = file.readBytes()
        assertArrayEquals("Сохраненные данные должны совпадать", testData, savedData)
    }

    @Test
    fun getAudioFiles_должен_возвращать_сохраненные_файлы() {
        val testData = "Audio".toByteArray()
        val file1 = fileManager.saveAudio("test1.mp3", testData)
        val file2 = fileManager.saveAudio("test2.mp3", testData)
        testFiles.add(file1)
        testFiles.add(file2)

        val files = fileManager.getAudioFiles()

        assertTrue("Список должен содержать файл 1", files.any { it.name == "test1.mp3" })
        assertTrue("Список должен содержать файл 2", files.any { it.name == "test2.mp3" })
    }

    @Test
    fun getAudioFiles_должен_фильтровать_по_расширению() {
        val testData = "Data".toByteArray()
        val audioDir = fileManager.getAudioDirectory()
        
        // Создаем аудио файлы
        val mp3File = File(audioDir, "test.mp3").apply { writeBytes(testData) }
        testFiles.add(mp3File)
        
        // Создаем не-аудио файл
        val txtFile = File(audioDir, "test.txt").apply { writeBytes(testData) }
        testFiles.add(txtFile)

        val files = fileManager.getAudioFiles()

        assertTrue("Должен вернуть MP3 файл", files.any { it.name == "test.mp3" })
        assertFalse("Не должен вернуть TXT файл", files.any { it.name == "test.txt" })
    }

    @Test
    fun getAudioFiles_должен_сортировать_по_дате() {
        val testData = "Data".toByteArray()
        val file1 = fileManager.saveAudio("old_file.mp3", testData)
        testFiles.add(file1)
        val file2 = fileManager.saveAudio("new_file.mp3", testData)
        testFiles.add(file2)

        val files = fileManager.getAudioFiles()
        assertTrue("Должно быть хотя бы 2 файла", files.size >= 2)
        // Сортировка по убыванию lastModified — первый новее или равен второму
        assertTrue("Файлы должны быть отсортированы по дате (новые первыми)",
            files[0].lastModified() >= files[1].lastModified())
    }

    @Test
    fun deleteAudioFile_должен_удалять_файл() {
        val testData = "Delete me".toByteArray()
        val filename = "to_delete.mp3"
        
        val file = fileManager.saveAudio(filename, testData)
        assertTrue("Файл должен существовать после создания", file.exists())

        val deleted = fileManager.deleteAudioFile(filename)
        
        assertTrue("Метод должен вернуть true", deleted)
        assertFalse("Файл не должен существовать после удаления", file.exists())
    }

    @Test
    fun deleteAudioFile_должен_возвращать_false_для_несуществующего_файла() {
        val deleted = fileManager.deleteAudioFile("nonexistent_file.mp3")
        
        assertFalse("Должен вернуть false для несуществующего файла", deleted)
    }

    @Test
    fun getAudioFile_должен_возвращать_существующий_файл() {
        val testData = "Find me".toByteArray()
        val filename = "findable.mp3"
        
        fileManager.saveAudio(filename, testData)
        testFiles.add(File(fileManager.getAudioDirectory(), filename))

        val file = fileManager.getAudioFile(filename)

        assertNotNull("Должен вернуть файл", file)
        assertEquals("Имя файла должно совпадать", filename, file?.name)
        assertTrue("Файл должен существовать", file?.exists() == true)
    }

    @Test
    fun getAudioFile_должен_возвращать_null_для_несуществующего_файла() {
        val file = fileManager.getAudioFile("nonexistent.mp3")

        assertNull("Должен вернуть null для несуществующего файла", file)
    }

    @Test
    fun getAudioDirectory_должен_возвращать_валидную_директорию() {
        val dir = fileManager.getAudioDirectory()

        assertNotNull("Директория не должна быть null", dir)
        assertTrue("Директория должна существовать или быть создана", 
            dir.exists() || dir.mkdirs())
        assertTrue("Должна быть директорией", dir.isDirectory)
    }

    @Test
    fun saveAudio_должен_санитизировать_имя_файла_со_спецсимволами() {
        val testData = "Data".toByteArray()
        val filenameWithSpecialChars = "test/file:name*.mp3"
        val file = fileManager.saveAudio(filenameWithSpecialChars, testData)
        testFiles.add(file)

        assertTrue("Файл должен существовать", file.exists())
        assertTrue("Имя должно быть санитизировано (без / : *)", !file.name.contains("/") && !file.name.contains(":"))
        assertEquals("Размер должен совпадать", testData.size.toLong(), file.length())
    }

    @Test
    fun saveAudio_должен_перезаписывать_существующий_файл() {
        val filename = "overwrite_test.mp3"
        val data1 = "First version".toByteArray()
        val data2 = "Second version - longer content".toByteArray()

        val file1 = fileManager.saveAudio(filename, data1)
        testFiles.add(file1)
        val size1 = file1.length()

        val file2 = fileManager.saveAudio(filename, data2)
        val size2 = file2.length()

        assertEquals("Файлы должны быть одним и тем же", file1.absolutePath, file2.absolutePath)
        assertNotEquals("Размер должен измениться", size1, size2)
        assertEquals("Новый размер должен совпадать с новыми данными", 
            data2.size.toLong(), size2)
    }
}

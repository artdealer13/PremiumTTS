package com.example.premiumtts.util

import android.content.Context
import android.content.Intent
import android.os.Environment
import androidx.core.content.FileProvider
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class FileManager(private val context: Context) {
    private val audioDir: File
        get() = context.getExternalFilesDir(Environment.DIRECTORY_MUSIC)
            ?: context.filesDir.resolve("audio").apply { mkdirs() }
    
    init {
        // Создаем директорию при инициализации
        audioDir.mkdirs()
    }
    
    /**
     * Сохраняет аудио файл. Атомарная запись: сначала во временный файл, затем переименование.
     */
    fun saveAudio(filename: String, audioData: ByteArray): File {
        val safeName = filename.replace(Regex("[^a-zA-Z0-9._-]"), "_")
        val targetFile = File(audioDir, safeName)
        val tempFile = File(audioDir, "$safeName.tmp")
        try {
            tempFile.writeBytes(audioData)
            if (!tempFile.renameTo(targetFile)) {
                targetFile.writeBytes(audioData)
            }
            tempFile.takeIf { it.exists() }?.delete()
        } catch (e: Exception) {
            tempFile.takeIf { it.exists() }?.delete()
            throw e
        }
        return targetFile
    }
    
    /**
     * Генерирует имя файла на основе текущей даты и времени
     */
    fun generateAudioFilename(voice: String, format: String = "mp3"): String {
        val timestamp = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.getDefault()).format(Date())
        return "tts_${voice}_$timestamp.$format"
    }
    
    /**
     * Получает список всех аудио файлов
     */
    fun getAudioFiles(): List<File> {
        return audioDir.listFiles()
            ?.filter { it.extension.lowercase() in listOf("mp3", "ogg", "wav") }
            ?.sortedByDescending { it.lastModified() }
            ?: emptyList()
    }
    
    /**
     * Удаляет аудио файл
     */
    fun deleteAudioFile(filename: String): Boolean {
        return File(audioDir, filename).delete()
    }
    
    /**
     * Получает путь к директории с аудио
     */
    fun getAudioDirectory(): File {
        return audioDir
    }
    
    /**
     * Получает файл по имени
     */
    fun getAudioFile(filename: String): File? {
        val file = File(audioDir, filename)
        return if (file.exists()) file else null
    }
    
    /**
     * Создает Intent для экспорта аудио файла
     */
    fun createExportIntent(file: File): Intent? {
        if (!file.exists()) return null
        
        val uri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            file
        )
        
        return Intent(Intent.ACTION_SEND).apply {
            type = "audio/*"
            putExtra(Intent.EXTRA_STREAM, uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
    }
    
    /**
     * Экспортировать аудио файл через Share Sheet
     */
    fun shareAudioFile(file: File) {
        createExportIntent(file)?.let { intent ->
            context.startActivity(Intent.createChooser(intent, "Поделиться аудио"))
        }
    }
}

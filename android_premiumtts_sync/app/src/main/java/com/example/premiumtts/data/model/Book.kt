package com.example.premiumtts.data.model

import androidx.room.Entity
import androidx.room.PrimaryKey

/**
 * Модель книги для читалки + TTS
 */
@Entity(tableName = "books")
data class Book(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0,
    val title: String,
    val author: String = "Неизвестный автор",
    val filePath: String,
    val format: BookFormat,
    val coverPath: String? = null,
    val currentPosition: Int = 0, // Текущая позиция чтения (номер предложения)
    val totalSentences: Int = 0,
    val addedAt: Long = 0L,
    val lastReadAt: Long = 0L
)

enum class BookFormat {
    TXT,
    EPUB,
    HTML,
    FB2
}

/**
 * Сегмент текста для отображения и озвучивания
 */
data class TextSegment(
    val index: Int,
    val text: String,
    val isHighlighted: Boolean = false
)

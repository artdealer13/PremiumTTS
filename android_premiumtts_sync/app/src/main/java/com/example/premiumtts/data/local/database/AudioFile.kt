package com.example.premiumtts.data.local.database

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "audio_files")
data class AudioFile(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0,
    val filename: String,
    val filePath: String,
    val size: Long,
    val voice: String,
    val language: String,
    val text: String = "",
    val createdAt: Long = 0L
)

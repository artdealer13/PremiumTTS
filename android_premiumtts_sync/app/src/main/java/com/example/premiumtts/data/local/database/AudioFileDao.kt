package com.example.premiumtts.data.local.database

import androidx.room.*
import kotlinx.coroutines.flow.Flow

@Dao
interface AudioFileDao {
    
    @Query("SELECT * FROM audio_files ORDER BY createdAt DESC")
    fun getAllAudioFiles(): Flow<List<AudioFile>>
    
    @Query("SELECT * FROM audio_files WHERE id = :id")
    suspend fun getAudioFileById(id: Long): @JvmSuppressWildcards AudioFile?
    
    @Query("SELECT * FROM audio_files WHERE filename = :filename")
    suspend fun getAudioFileByFilename(filename: String): @JvmSuppressWildcards AudioFile?
    
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAudioFile(audioFile: AudioFile): @JvmSuppressWildcards Long
    
    @Delete
    suspend fun deleteAudioFile(audioFile: AudioFile): @JvmSuppressWildcards Int
    
    @Query("DELETE FROM audio_files WHERE id = :id")
    suspend fun deleteAudioFileById(id: Long): @JvmSuppressWildcards Int
    
    @Query("DELETE FROM audio_files WHERE filename = :filename")
    suspend fun deleteAudioFileByFilename(filename: String): @JvmSuppressWildcards Int
    
    @Query("DELETE FROM audio_files")
    suspend fun deleteAll(): @JvmSuppressWildcards Int
}

package com.example.premiumtts.data.local.database

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters
import com.example.premiumtts.data.model.Book
import com.example.premiumtts.data.model.BookFormat

class Converters {
    @TypeConverter
    fun fromBookFormat(value: BookFormat): String = value.name
    
    @TypeConverter
    fun toBookFormat(value: String): BookFormat = BookFormat.valueOf(value)
}

@Database(
    entities = [AudioFile::class, Book::class],
    version = 2,
    exportSchema = false
)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {
    
    abstract fun audioFileDao(): AudioFileDao
    abstract fun bookDao(): BookDao
    
    companion object {
        @Volatile
        private var INSTANCE: AppDatabase? = null
        
        fun getDatabase(context: Context): AppDatabase {
            return INSTANCE ?: synchronized(this) {
                val instance = Room.databaseBuilder(
                    context.applicationContext,
                    AppDatabase::class.java,
                    "premium_tts_database"
                )
                    .fallbackToDestructiveMigration()
                    .build()
                INSTANCE = instance
                instance
            }
        }
    }
}

package com.example.premiumtts.data.local.database

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import com.example.premiumtts.data.model.Book
import kotlinx.coroutines.flow.Flow

/**
 * DAO для работы с книгами
 */
@Dao
interface BookDao {
    @Query("SELECT * FROM books ORDER BY lastReadAt DESC")
    fun getAllBooks(): Flow<List<Book>>

    @Query("SELECT * FROM books WHERE id = :bookId")
    suspend fun getBookById(bookId: Long): @JvmSuppressWildcards Book?

    @Query("SELECT * FROM books WHERE filePath = :filePath")
    suspend fun getBookByFilePath(filePath: String): @JvmSuppressWildcards Book?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertBook(book: Book): @JvmSuppressWildcards Long

    @Update
    suspend fun updateBook(book: Book): @JvmSuppressWildcards Int

    @Delete
    suspend fun deleteBook(book: Book): @JvmSuppressWildcards Int

    @Query("UPDATE books SET currentPosition = :position, lastReadAt = :timestamp WHERE id = :bookId")
    suspend fun updateReadingPosition(bookId: Long, position: Int, timestamp: Long): @JvmSuppressWildcards Int

    @Query("DELETE FROM books WHERE id = :bookId")
    suspend fun deleteBookById(bookId: Long): @JvmSuppressWildcards Int
}

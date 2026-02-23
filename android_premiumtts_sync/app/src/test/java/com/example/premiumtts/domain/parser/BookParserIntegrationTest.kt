package com.example.premiumtts.domain.parser

import com.example.premiumtts.data.model.BookFormat
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Test
import java.io.File

/**
 * Integration тесты для парсеров с реальными файлами
 * Phase 2: Проверка edge cases и производительности
 */
class BookParserIntegrationTest {

    private fun getResourceFile(filename: String): File {
        val resource = javaClass.classLoader?.getResource("books/$filename")
        assertNotNull("Test file not found: $filename", resource)
        return File(resource!!.toURI())
    }

    @Test
    fun `Fb2BookParser парсит реальный FB2 файл`() = runTest {
        val parser = Fb2BookParser()
        val file = getResourceFile("simple.fb2")
        
        val result = parser.parse(file)
        
        assertTrue("Парсинг должен быть успешным", result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        
        // Проверяем метаданные
        assertEquals("Простая тестовая книга", success.title)
        assertEquals("Иван Тестовый", success.author)
        assertEquals(BookFormat.FB2, success.format)
        
        // Проверяем наличие текста из обеих глав
        assertTrue("Текст должен содержать первую главу", 
            success.content.contains("первый параграф тестовой книги"))
        assertTrue("Текст должен содержать вторую главу", 
            success.content.contains("Вторая глава книги"))
    }

    @Test
    fun `Fb2BookParser обрабатывает битый FB2`() = runTest {
        val parser = Fb2BookParser()
        val file = getResourceFile("invalid.fb2")
        
        val result = parser.parse(file)
        
        // Битый FB2 не содержит валидных <body><p> тегов, поэтому вернется Error
        assertTrue("Битый файл без валидного контента должен вернуть Error", 
            result is BookParseResult.Error)
        
        val error = result as BookParseResult.Error
        assertTrue("Сообщение об ошибке должно содержать 'текста'", 
            error.message.contains("текста"))
    }

    @Test
    fun `EpubBookParser парсит реальный EPUB файл`() = runTest {
        val parser = EpubBookParser()
        val file = getResourceFile("simple.epub")
        
        val result = parser.parse(file)
        
        assertTrue("EPUB парсинг должен быть успешным", result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        
        // Проверяем метаданные из content.opf
        assertEquals("Тестовая EPUB книга", success.title)
        assertEquals("Тестовый Автор", success.author)
        assertEquals(BookFormat.EPUB, success.format)
        
        // Проверяем текст из chapter1.html
        assertTrue("Текст должен содержать содержимое главы", 
            success.content.contains("первый параграф тестовой книги в формате EPUB"))
    }

    @Test
    fun `TxtBookParser обрабатывает большой файл`() = runTest {
        val parser = TxtBookParser()
        val file = getResourceFile("large.txt")
        
        val startTime = System.currentTimeMillis()
        val result = parser.parse(file)
        val duration = System.currentTimeMillis() - startTime
        
        assertTrue("Большой файл должен парситься успешно", result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        
        assertTrue("Размер контента должен быть больше 100 байт", 
            success.content.length > 100)
        assertTrue("Парсинг большого файла должен быть быстрым (<1 сек)", 
            duration < 1000)
    }

    @Test
    fun `TxtBookParser обрабатывает пустой файл`() = runTest {
        val parser = TxtBookParser()
        val file = getResourceFile("empty.txt")
        
        val result = parser.parse(file)
        
        assertTrue("Пустой файл должен парситься успешно", result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertEquals("Контент должен быть пустым", "", success.content)
    }

    @Test
    fun `TxtBookParser обрабатывает специальные символы`() = runTest {
        val parser = TxtBookParser()
        val file = getResourceFile("utf16.txt")
        
        val result = parser.parse(file)
        
        assertTrue("Файл со специальными символами должен парситься", 
            result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        
        // Проверяем, что специальные символы сохранились
        assertTrue("Должны быть математические символы", 
            success.content.contains("α") || success.content.contains("beta"))
        assertTrue("Должен быть смешанный текст", 
            success.content.contains("English") || success.content.contains("русским"))
    }

    @Test
    fun `Benchmark - производительность парсеров`() = runTest {
        val parsers = listOf(
            "TXT" to TxtBookParser(),
            "FB2" to Fb2BookParser(),
            "EPUB" to EpubBookParser()
        )
        
        val files = listOf(
            "large.txt" to "TXT",
            "simple.fb2" to "FB2",
            "simple.epub" to "EPUB"
        )
        
        files.forEach { (filename, format) ->
            val parser = parsers.find { it.first == format }?.second!!
            val file = getResourceFile(filename)
            
            // Прогрев
            parser.parse(file)
            
            // Измерение
            val startTime = System.currentTimeMillis()
            val result = parser.parse(file)
            val duration = System.currentTimeMillis() - startTime
            
            assertTrue("$format парсинг должен быть успешным", result is BookParseResult.Success)
            println("[$format] $filename: ${duration}ms")
            
            // Все форматы должны парситься быстро
            assertTrue("$format парсинг должен быть быстрым (<2 сек)", duration < 2000)
        }
    }

    @Test
    fun `Edge case - файл с очень длинной строкой без переносов`() = runTest {
        val parser = TxtBookParser()
        val longLine = "Слово ".repeat(10000) // ~60KB текста без переносов строк
        val file = File.createTempFile("longline", ".txt")
        file.writeText(longLine)
        file.deleteOnExit()
        
        val result = parser.parse(file)
        
        assertTrue("Длинная строка должна парситься", result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertEquals("Длина контента должна соответствовать", longLine.length, success.content.length)
    }

    @Test
    fun `Edge case - файл только с эмодзи`() = runTest {
        val parser = TxtBookParser()
        val emojiText = "😀 🎉 📚 ✅ 💯 🔥 ⚡ 🌟"
        val file = File.createTempFile("emoji", ".txt")
        file.writeText(emojiText)
        file.deleteOnExit()
        
        val result = parser.parse(file)
        
        assertTrue("Эмодзи должны парситься", result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertTrue("Эмодзи должны сохраниться", success.content.contains("😀"))
    }
}

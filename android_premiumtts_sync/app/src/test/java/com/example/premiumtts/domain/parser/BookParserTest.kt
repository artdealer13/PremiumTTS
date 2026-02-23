package com.example.premiumtts.domain.parser

import com.example.premiumtts.data.model.BookFormat
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/**
 * Тесты для парсеров книг (EPUB, FB2, TXT, HTML)
 */
class BookParserTest {

    @get:Rule
    val tempFolder = TemporaryFolder()

    @Test
    fun `TxtBookParser парсит простой текст`() = runTest {
        val parser = TxtBookParser()
        val text = "Первая строка.\nВторая строка.\nТретья строка."
        val file = tempFolder.newFile("test.txt")
        file.writeText(text)
        
        val result = parser.parse(file)
        
        assertTrue(result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertEquals(text, success.content)
        assertEquals("test", success.title)
        assertEquals(BookFormat.TXT, success.format)
    }

    @Test
    fun `TxtBookParser обрабатывает пустой файл`() = runTest {
        val parser = TxtBookParser()
        val file = tempFolder.newFile("empty.txt")
        file.writeText("")
        
        val result = parser.parse(file)
        
        assertTrue(result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertEquals("", success.content)
    }

    @Test
    fun `HtmlBookParser извлекает текст из HTML`() = runTest {
        val parser = HtmlBookParser()
        val html = """
            <html>
                <body>
                    <h1>Заголовок</h1>
                    <p>Первый параграф.</p>
                    <p>Второй параграф.</p>
                </body>
            </html>
        """.trimIndent()
        val file = tempFolder.newFile("test.html")
        file.writeText(html)
        
        val result = parser.parse(file)
        
        assertTrue(result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertTrue(success.content.contains("Заголовок"))
        assertTrue(success.content.contains("Первый параграф"))
        assertTrue(success.content.contains("Второй параграф"))
    }

    @Test
    fun `HtmlBookParser удаляет теги script и style`() = runTest {
        val parser = HtmlBookParser()
        val html = """
            <html>
                <head>
                    <style>body { color: red; }</style>
                    <script>alert('test');</script>
                </head>
                <body>
                    <p>Видимый текст</p>
                </body>
            </html>
        """.trimIndent()
        val file = tempFolder.newFile("test2.html")
        file.writeText(html)
        
        val result = parser.parse(file)
        
        assertTrue(result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertFalse(success.content.contains("alert"))
        assertFalse(success.content.contains("color: red"))
        assertTrue(success.content.contains("Видимый текст"))
    }

    @Test
    fun `Fb2BookParser парсит базовую структуру FB2`() = runTest {
        val parser = Fb2BookParser()
        val fb2 = """
            <?xml version="1.0" encoding="utf-8"?>
            <FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">
                <description>
                    <title-info>
                        <book-title>Название книги</book-title>
                        <author>
                            <first-name>Иван</first-name>
                            <last-name>Петров</last-name>
                        </author>
                    </title-info>
                </description>
                <body>
                    <section>
                        <p>Первое предложение.</p>
                        <p>Второе предложение.</p>
                    </section>
                </body>
            </FictionBook>
        """.trimIndent()
        val file = tempFolder.newFile("test.fb2")
        file.writeText(fb2)
        
        val result = parser.parse(file)
        
        // Debug output
        if (result is BookParseResult.Error) {
            println("ERROR: ${result.message}")
        }
        if (result is BookParseResult.Success) {
            println("SUCCESS:")
            println("  Title: ${result.title}")
            println("  Author: ${result.author}")
            println("  Content length: ${result.content.length}")
            println("  Content: ${result.content}")
        }
        
        assertTrue(result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertTrue("Content should contain 'Первое предложение', got: ${success.content}", 
            success.content.contains("Первое предложение"))
        assertTrue("Content should contain 'Второе предложение', got: ${success.content}",
            success.content.contains("Второе предложение"))
        assertTrue("Title should contain 'Название книги', got: ${success.title}",
            success.title.contains("Название книги"))
        assertTrue("Author should contain 'Иван' and 'Петров', got: ${success.author}",
            success.author.contains("Иван") && success.author.contains("Петров"))
    }

    @Test
    fun `Fb2BookParser обрабатывает пустые параграфы`() = runTest {
        val parser = Fb2BookParser()
        val fb2 = """
            <?xml version="1.0" encoding="utf-8"?>
            <FictionBook>
                <body>
                    <section>
                        <p>Текст</p>
                        <p></p>
                        <p>Еще текст</p>
                    </section>
                </body>
            </FictionBook>
        """.trimIndent()
        val file = tempFolder.newFile("test2.fb2")
        file.writeText(fb2)
        
        val result = parser.parse(file)
        
        assertTrue(result is BookParseResult.Success)
        val success = result as BookParseResult.Success
        assertTrue(success.content.contains("Текст"))
        assertTrue(success.content.contains("Еще текст"))
    }

    @Test
    fun `BookParserManager выбирает правильный парсер для TXT`() {
        val manager = BookParserManager()
        val file = File("test.txt")
        val parser = manager.getParser(file)
        
        assertTrue(parser is TxtBookParser)
    }

    @Test
    fun `BookParserManager выбирает правильный парсер для EPUB`() {
        val manager = BookParserManager()
        val file = File("book.epub")
        val parser = manager.getParser(file)
        
        assertTrue(parser is EpubBookParser)
    }

    @Test
    fun `BookParserManager выбирает правильный парсер для FB2`() {
        val manager = BookParserManager()
        val file = File("document.fb2")
        val parser = manager.getParser(file)
        
        assertTrue(parser is Fb2BookParser)
    }

    @Test
    fun `BookParserManager выбирает правильный парсер для HTML`() {
        val manager = BookParserManager()
        val file = File("page.html")
        val parser = manager.getParser(file)
        
        assertTrue(parser is HtmlBookParser)
    }

    @Test
    fun `BookParserManager возвращает null для неизвестных расширений`() {
        val manager = BookParserManager()
        val file = File("unknown.xyz")
        val parser = manager.getParser(file)
        
        assertNull(parser)
    }

    @Test
    fun `BookParserManager регистронезависим`() {
        val manager = BookParserManager()
        
        assertTrue(manager.getParser(File("BOOK.EPUB")) is EpubBookParser)
        assertTrue(manager.getParser(File("Document.FB2")) is Fb2BookParser)
        assertTrue(manager.getParser(File("Page.HTML")) is HtmlBookParser)
    }
}

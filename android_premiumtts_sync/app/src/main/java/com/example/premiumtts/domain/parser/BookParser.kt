package com.example.premiumtts.domain.parser

import com.example.premiumtts.data.model.Book
import com.example.premiumtts.data.model.BookFormat
import timber.log.Timber
import java.io.File

/**
 * Интерфейс для парсеров книг разных форматов
 */
interface BookParser {
    fun canParse(file: File): Boolean
    suspend fun parse(file: File): BookParseResult
}

/**
 * Результат парсинга книги
 */
sealed class BookParseResult {
    data class Success(
        val title: String,
        val author: String,
        val content: String,
        val format: BookFormat
    ) : BookParseResult()
    
    data class Error(val message: String) : BookParseResult()
}

/**
 * Парсер для текстовых файлов (.txt)
 */
class TxtBookParser : BookParser {
    override fun canParse(file: File): Boolean {
        return file.extension.lowercase() == "txt"
    }

    override suspend fun parse(file: File): BookParseResult {
        return try {
            Timber.d("Parsing TXT file: ${file.name}, size: ${file.length()} bytes")
            val content = file.readText(Charsets.UTF_8)
            val title = file.nameWithoutExtension
            
            Timber.i("TXT parsed successfully: title='$title', length=${content.length}")
            BookParseResult.Success(
                title = title,
                author = "Неизвестный автор",
                content = content,
                format = BookFormat.TXT
            )
        } catch (e: Exception) {
            Timber.e(e, "Failed to parse TXT file: ${file.name}")
            BookParseResult.Error("Ошибка чтения файла: ${e.message}")
        }
    }
}

/**
 * Парсер для EPUB книг
 * EPUB = ZIP архив с XHTML/HTML файлами
 */
class EpubBookParser : BookParser {
    override fun canParse(file: File): Boolean {
        return file.extension.lowercase() == "epub"
    }

    override suspend fun parse(file: File): BookParseResult {
        return try {
            Timber.d("Parsing EPUB file: ${file.name}, size: ${file.length()} bytes")
            val zipInputStream = java.util.zip.ZipInputStream(file.inputStream())
            var title = file.nameWithoutExtension
            var author = "Неизвестный автор"
            val contentBuilder = StringBuilder()
            var entry: java.util.zip.ZipEntry?

            while (zipInputStream.nextEntry.also { entry = it } != null) {
                val entryName = entry?.name ?: ""
                
                // Парсим content.opf для метаданных
                if (entryName.endsWith(".opf")) {
                    val opfContent = zipInputStream.readBytes().toString(Charsets.UTF_8)
                    title = extractXmlTag(opfContent, "dc:title") ?: title
                    author = extractXmlTag(opfContent, "dc:creator") ?: author
                }
                
                // Читаем содержимое из HTML/XHTML файлов
                if (entryName.endsWith(".html") || entryName.endsWith(".xhtml") || entryName.endsWith(".htm")) {
                    val htmlContent = zipInputStream.readBytes().toString(Charsets.UTF_8)
                    val doc = org.jsoup.Jsoup.parse(htmlContent)
                    val text = doc.body()?.text() ?: ""
                    if (text.isNotBlank()) {
                        contentBuilder.append(text).append("\n\n")
                    }
                }
                
                zipInputStream.closeEntry()
            }
            zipInputStream.close()

            if (contentBuilder.isEmpty()) {
                Timber.w("EPUB file has no content: ${file.name}")
                return BookParseResult.Error("EPUB файл не содержит текста")
            }

            Timber.i("EPUB parsed successfully: title='$title', author='$author', length=${contentBuilder.length}")
            BookParseResult.Success(
                title = title,
                author = author,
                content = contentBuilder.toString().trim(),
                format = BookFormat.EPUB
            )
        } catch (e: Exception) {
            Timber.e(e, "Failed to parse EPUB file: ${file.name}")
            BookParseResult.Error("Ошибка чтения EPUB: ${e.message}")
        }
    }

    private fun extractXmlTag(xml: String, tagName: String): String? {
        val startTag = "<$tagName"
        val endTag = "</$tagName>"
        
        val startIndex = xml.indexOf(startTag)
        if (startIndex == -1) return null
        
        val contentStart = xml.indexOf('>', startIndex) + 1
        val contentEnd = xml.indexOf(endTag, contentStart)
        
        if (contentEnd == -1) return null
        
        return xml.substring(contentStart, contentEnd).trim()
    }
}

/**
 * Парсер для FB2 книг (FictionBook 2.0)
 * Использует jsoup для безопасного парсинга XML
 */
class Fb2BookParser : BookParser {
    override fun canParse(file: File): Boolean {
        return file.extension.lowercase() == "fb2"
    }

    override suspend fun parse(file: File): BookParseResult {
        return try {
            Timber.d("Parsing FB2 file: ${file.name}, size: ${file.length()} bytes")
            val xmlContent = file.readText(Charsets.UTF_8)
            val doc = org.jsoup.Jsoup.parse(xmlContent, "", org.jsoup.parser.Parser.xmlParser())
            
            // Извлекаем метаданные
            val title = doc.select("book-title").first()?.text()?.trim() 
                ?: file.nameWithoutExtension
            val firstName = doc.select("first-name").first()?.text()?.trim() ?: ""
            val lastName = doc.select("last-name").first()?.text()?.trim() ?: ""
            val author = "$firstName $lastName".trim().ifEmpty { "Неизвестный автор" }
            
            // Извлекаем текст из всех параграфов <p> внутри <body>
            val paragraphs = doc.select("body p")
            val contentBuilder = StringBuilder()
            
            for (p in paragraphs) {
                val text = p.text().trim()
                if (text.isNotBlank()) {
                    contentBuilder.append(text).append("\n\n")
                }
            }
            
            if (contentBuilder.isEmpty()) {
                Timber.w("FB2 file has no content: ${file.name}")
                return BookParseResult.Error("FB2 файл не содержит текста")
            }
            
            Timber.i("FB2 parsed successfully: title='$title', author='$author', length=${contentBuilder.length}")
            BookParseResult.Success(
                title = title,
                author = author,
                content = contentBuilder.toString().trim(),
                format = BookFormat.FB2
            )
        } catch (e: Exception) {
            Timber.e(e, "Failed to parse FB2 file: ${file.name}")
            BookParseResult.Error("Ошибка парсинга FB2: ${e.message}")
        }
    }
}

/**
 * Парсер для HTML файлов
 */
class HtmlBookParser : BookParser {
    override fun canParse(file: File): Boolean {
        return file.extension.lowercase() in listOf("html", "htm")
    }

    override suspend fun parse(file: File): BookParseResult {
        return try {
            val html = file.readText(Charsets.UTF_8)
            val doc = org.jsoup.Jsoup.parse(html)
            
            val title = doc.select("title").text().ifEmpty { file.nameWithoutExtension }
            val author = doc.select("meta[name=author]").attr("content")
                .ifEmpty { "Неизвестный автор" }
            
            val content = doc.body().text()
            
            BookParseResult.Success(
                title = title,
                author = author,
                content = content,
                format = BookFormat.HTML
            )
        } catch (e: Exception) {
            BookParseResult.Error("Ошибка парсинга HTML: ${e.message}")
        }
    }
}

/**
 * Менеджер парсеров - выбирает подходящий парсер для файла
 */
class BookParserManager {
    private val parsers = listOf(
        EpubBookParser(),
        Fb2BookParser(),
        TxtBookParser(),
        HtmlBookParser()
    )

    fun getParser(file: File): BookParser? {
        return parsers.firstOrNull { it.canParse(file) }
    }

    suspend fun parse(file: File): BookParseResult {
        val parser = getParser(file)
            ?: return BookParseResult.Error("Неподдерживаемый формат файла: ${file.extension}")
        
        return parser.parse(file)
    }
}

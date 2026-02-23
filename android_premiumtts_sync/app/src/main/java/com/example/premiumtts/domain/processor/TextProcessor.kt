package com.example.premiumtts.domain.processor

object TextProcessor {
    const val DEFAULT_MAX_LENGTH = 4000
    const val MAX_TOTAL_LENGTH = 50_000
    const val MAX_CHUNKS = 20
    
    /**
     * Разбивает текст на части, не превышающие максимальную длину.
     * Приоритет разбиения: параграфы -> предложения -> слова.
     * Гарантирует: все части <= maxLength, пустые части отфильтрованы.
     */
    fun splitText(text: String, maxLength: Int = DEFAULT_MAX_LENGTH): List<String> {
        val trimmed = text.trim()
        if (trimmed.isEmpty()) return emptyList()
        if (trimmed.length <= maxLength) return listOf(trimmed)
        
        // Сначала пытаемся разбить по параграфам
        val paragraphs = trimmed.split("\n\n")
        if (paragraphs.size > 1) {
            val chunks = mutableListOf<String>()
            var currentChunk = StringBuilder()
            
            for (paragraph in paragraphs) {
                val para = paragraph.trim()
                if (para.isEmpty()) continue
                
                // Один параграф длиннее maxLength — разбиваем рекурсивно
                if (para.length > maxLength) {
                    if (currentChunk.isNotEmpty()) {
                        chunks.add(currentChunk.toString())
                        currentChunk = StringBuilder()
                    }
                    chunks.addAll(splitLongText(para, maxLength))
                    continue
                }
                
                if (currentChunk.isEmpty()) {
                    currentChunk.append(para)
                } else if (currentChunk.length + para.length + 2 <= maxLength) {
                    currentChunk.append("\n\n").append(para)
                } else {
                    chunks.add(currentChunk.toString())
                    currentChunk = StringBuilder(para)
                }
            }
            
            if (currentChunk.isNotEmpty()) {
                chunks.add(currentChunk.toString())
            }
            
            if (chunks.all { it.length <= maxLength }) {
                return chunks.filter { it.isNotBlank() }
            }
        }
        
        // Если не получилось по параграфам, разбиваем по предложениям
        val sentences = trimmed.split(Regex("(?<=[.!?])\\s+"))
        if (sentences.size > 1) {
            val chunks = mutableListOf<String>()
            var currentChunk = StringBuilder()
            
            for (sentence in sentences) {
                val s = sentence.trim()
                if (s.isEmpty()) continue
                if (s.length > maxLength) {
                    if (currentChunk.isNotEmpty()) {
                        chunks.add(currentChunk.toString())
                        currentChunk = StringBuilder()
                    }
                    chunks.addAll(splitLongText(s, maxLength))
                    continue
                }
                if (currentChunk.isEmpty()) {
                    currentChunk.append(s)
                } else if (currentChunk.length + s.length + 1 <= maxLength) {
                    currentChunk.append(" ").append(s)
                } else {
                    chunks.add(currentChunk.toString())
                    currentChunk = StringBuilder(s)
                }
            }
            
            if (currentChunk.isNotEmpty()) {
                chunks.add(currentChunk.toString())
            }
            
            if (chunks.all { it.length <= maxLength }) {
                return chunks.filter { it.isNotBlank() }
            }
        }
        
        // Последний вариант - разбиение по словам
        val words = trimmed.split(Regex("\\s+"))
        val chunks = mutableListOf<String>()
        var currentChunk = StringBuilder()
        
        for (word in words) {
            // Если одно слово длиннее maxLength, разбиваем его посимвольно
            if (word.length > maxLength) {
                // Сначала сохраняем текущий chunk, если он не пустой
                if (currentChunk.isNotEmpty()) {
                    chunks.add(currentChunk.toString())
                    currentChunk = StringBuilder()
                }
                // Разбиваем длинное слово на части
                var start = 0
                while (start < word.length) {
                    val end = minOf(start + maxLength, word.length)
                    chunks.add(word.substring(start, end))
                    start = end
                }
            } else if (currentChunk.isEmpty()) {
                currentChunk.append(word)
            } else if (currentChunk.length + word.length + 1 <= maxLength) {
                currentChunk.append(" ").append(word)
            } else {
                chunks.add(currentChunk.toString())
                currentChunk = StringBuilder(word)
            }
        }
        
        if (currentChunk.isNotEmpty()) {
            chunks.add(currentChunk.toString())
        }
        
        return chunks.filter { it.isNotBlank() }
    }
    
    /**
     * Разбивает длинный текст посимвольно (fallback).
     */
    private fun splitLongText(text: String, maxLength: Int): List<String> {
        val result = mutableListOf<String>()
        var start = 0
        while (start < text.length) {
            val end = minOf(start + maxLength, text.length)
            result.add(text.substring(start, end))
            start = end
        }
        return result
    }
    
    /**
     * Очищает текст от лишних пробелов и символов
     */
    fun cleanText(text: String): String {
        return text.trim()
            .replace(Regex("\\s+"), " ")
            .replace(Regex("\\n{3,}"), "\n\n")
    }
    
    /**
     * Проверяет, не превышает ли текст максимальную длину
     */
    fun isTextTooLong(text: String, maxLength: Int = DEFAULT_MAX_LENGTH): Boolean {
        return text.length > maxLength
    }
}

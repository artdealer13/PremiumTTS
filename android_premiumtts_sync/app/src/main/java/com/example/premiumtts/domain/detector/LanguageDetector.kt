package com.example.premiumtts.domain.detector

data class Segment(
    val text: String,
    val language: String // "ru-RU" or "en-US"
)

class LanguageDetector {
    companion object {
        private val COMMON_ENGLISH_WORDS = setOf(
            "the", "is", "are", "was", "were", "be", "been", "being",
            "have", "has", "had", "having", "do", "does", "did", "doing",
            "will", "would", "should", "could", "can", "may", "might",
            "this", "that", "these", "those", "a", "an", "and", "or", "but",
            "in", "on", "at", "to", "for", "of", "with", "by", "from",
            "as", "it", "he", "she", "they", "we", "you", "i", "me", "him", "her", "us", "them"
        )
        
        private val CYRILLIC_PATTERN = Regex("[\\u0400-\\u04FF]")
        private val LATIN_PATTERN = Regex("[a-zA-Z]")
    }
    
    /**
     * Определяет язык текста на уровне слов
     * Возвращает список сегментов с определенным языком
     */
    fun detectSegments(text: String): List<Segment> {
        if (text.isBlank()) return emptyList()
        
        val words = text.split(Regex("\\s+"))
        val segments = mutableListOf<Segment>()
        var currentSegment = StringBuilder()
        var currentLanguage: String? = null
        
        for (word in words) {
            if (word.isBlank()) {
                if (currentSegment.isNotEmpty()) {
                    currentSegment.append(" ")
                }
                continue
            }
            
            val wordLanguage = detectWordLanguage(word)
            
            if (currentLanguage == null) {
                currentLanguage = wordLanguage
                currentSegment.append(word)
            } else if (currentLanguage == wordLanguage) {
                currentSegment.append(" ").append(word)
            } else {
                // Сохраняем текущий сегмент
                if (currentSegment.isNotEmpty()) {
                    segments.add(Segment(currentSegment.toString().trim(), currentLanguage))
                }
                // Начинаем новый сегмент
                currentLanguage = wordLanguage
                currentSegment = StringBuilder(word)
            }
        }
        
        // Добавляем последний сегмент
        if (currentSegment.isNotEmpty() && currentLanguage != null) {
            segments.add(Segment(currentSegment.toString().trim(), currentLanguage))
        }
        
        return segments.ifEmpty { listOf(Segment(text, detectTextLanguage(text))) }
    }
    
    /**
     * Определяет язык одного слова
     */
    private fun detectWordLanguage(word: String): String {
        val cleanWord = word.lowercase().replace(Regex("[^\\p{L}]"), "")
        
        if (cleanWord.isEmpty()) return "ru-RU" // По умолчанию
        
        // Проверяем наличие кириллицы
        if (CYRILLIC_PATTERN.containsMatchIn(cleanWord)) {
            return "ru-RU"
        }
        
        // Проверяем наличие латиницы
        if (LATIN_PATTERN.containsMatchIn(cleanWord)) {
            // Если это известное английское слово, то английский
            if (COMMON_ENGLISH_WORDS.contains(cleanWord)) {
                return "en-US"
            }
            // Иначе проверяем процент латиницы
            val latinCount = cleanWord.count { it in 'a'..'z' || it in 'A'..'Z' }
            if (latinCount > cleanWord.length * 0.5) {
                return "en-US"
            }
        }
        
        // По умолчанию русский
        return "ru-RU"
    }
    
    /**
     * Определяет язык всего текста (упрощенный метод)
     */
    fun detectTextLanguage(text: String): String {
        if (text.isBlank()) return "ru-RU"
        
        val cyrillicCount = text.count { it in '\u0400'..'\u04FF' }
        val latinCount = text.count { it in 'a'..'z' || it in 'A'..'Z' }
        
        return if (cyrillicCount > latinCount) "ru-RU" else "en-US"
    }
}

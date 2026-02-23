package com.example.premiumtts.domain.processor

import com.example.premiumtts.data.model.TextSegment

/**
 * Разбивает текст на сегменты (предложения) для подсветки при чтении + TTS
 */
object TextSegmenter {
    
    // Регулярка для разбиения на предложения
    private val sentencePattern = Regex(
        """[^.!?]+[.!?]+|[^.!?]+$""",
        RegexOption.MULTILINE
    )

    /**
     * Разбивает текст на предложения для подсветки
     */
    fun segmentText(text: String): List<TextSegment> {
        if (text.isBlank()) return emptyList()
        
        // Простая очистка HTML entities
        val cleanText = text
            .replace("&nbsp;", " ")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
            .replace("&amp;", "&")
            .replace("&quot;", "\"")
        
        // Разбиваем на предложения
        val sentences = sentencePattern.findAll(cleanText)
            .map { it.value.trim() }
            .filter { it.isNotBlank() }
            .toList()
        
        return sentences.mapIndexed { index, sentence ->
            TextSegment(
                index = index,
                text = sentence,
                isHighlighted = false
            )
        }
    }

    /**
     * Разбивает длинное предложение на части если больше maxLength символов
     */
    fun splitLongSentence(sentence: String, maxLength: Int = 1000): List<String> {
        if (sentence.length <= maxLength) return listOf(sentence)
        
        val words = sentence.split(Regex("\\s+"))
        val parts = mutableListOf<String>()
        var currentPart = StringBuilder()
        
        for (word in words) {
            if (currentPart.length + word.length + 1 > maxLength) {
                if (currentPart.isNotEmpty()) {
                    parts.add(currentPart.toString().trim())
                    currentPart = StringBuilder()
                }
            }
            if (currentPart.isNotEmpty()) {
                currentPart.append(" ")
            }
            currentPart.append(word)
        }
        
        if (currentPart.isNotEmpty()) {
            parts.add(currentPart.toString().trim())
        }
        
        return parts
    }

    /**
     * Получает контекст вокруг текущего предложения для отображения
     */
    fun getContext(
        segments: List<TextSegment>,
        currentIndex: Int,
        contextSize: Int = 5
    ): List<TextSegment> {
        val startIndex = maxOf(0, currentIndex - contextSize)
        val endIndex = minOf(segments.size, currentIndex + contextSize + 1)
        
        return segments.subList(startIndex, endIndex).map { segment ->
            segment.copy(isHighlighted = segment.index == currentIndex)
        }
    }
}

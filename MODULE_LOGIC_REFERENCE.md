# 📚 Справочник логики модулей Python → Kotlin

## 🎯 Назначение
Этот файл содержит **полную логику** всех модулей Python проекта для переиспользования в Android Kotlin версии.

---

## 1. Language Detector (language_detector.py)

### Назначение
Определяет язык сегментов в смешанном русско-английском тексте на уровне слов.

### Алгоритм
1. Разбить текст на слова (сохраняя пробелы)
2. Для каждого слова определить язык:
   - Если есть кириллица → `ru-RU`
   - Если только латиница + слово в списке английских → `en-US`
   - Если смешанное → по преобладанию символов
3. Объединить слова одного языка в сегменты
4. Объединить маленькие сегменты (< 3 символа) с соседними

### Python код (90 строк)
```python
class LanguageDetector:
    COMMON_ENGLISH_WORDS = {
        'my', 'is', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 
        'to', 'for', 'of', 'with', 'by', 'from', 'as', 'be', 'have', 'has', 
        'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 
        'might', 'can', 'this', 'that', 'these', 'those', 'i', 'you', 'he', 
        'she', 'it', 'we', 'they', 'am', 'are', 'was', 'were'
    }
    
    CYRILLIC_PATTERN = r'[а-яёА-ЯЁ]'
    LATIN_PATTERN = r'[a-zA-Z]'
    
    def detect_segments(self, text: str) -> List[Dict[str, Any]]:
        segments = []
        words = re.findall(r'\S+|\s+', text)  # Слова + пробелы
        
        current_segment = ""
        current_language = None
        
        for word in words:
            word_stripped = word.strip()
            if not word_stripped:
                if current_segment:
                    current_segment += word
                continue
            
            word_language = self._detect_word_language(word, word_stripped, current_language)
            
            # Если язык изменился - сохранить текущий сегмент
            if current_language and current_language != word_language and current_segment.strip():
                segments.append({
                    'text': current_segment.strip(),
                    'language': current_language,
                    'confidence': 0.95
                })
                current_segment = word
            else:
                current_segment += word
            
            current_language = word_language
        
        # Добавить последний сегмент
        if current_segment.strip():
            segments.append({
                'text': current_segment.strip(),
                'language': current_language or 'ru-RU',
                'confidence': 0.95 if current_language else 0.5
            })
        
        return self._merge_segments(segments)
    
    def _detect_word_language(self, word: str, word_stripped: str, current_language: str) -> str:
        has_cyrillic = bool(re.search(self.CYRILLIC_PATTERN, word))
        has_latin = bool(re.search(self.LATIN_PATTERN, word))
        
        if has_cyrillic and not has_latin:
            return 'ru-RU'
        elif has_latin and not has_cyrillic:
            word_lower = word_stripped.lower().rstrip('.,!?;:')
            if word_lower in self.COMMON_ENGLISH_WORDS or re.search(r'[aeiouAEIOU]', word) or len(word_stripped) >= 2:
                return 'en-US'
            return current_language or 'en-US'
        elif has_cyrillic and has_latin:
            cyrillic_count = len(re.findall(self.CYRILLIC_PATTERN, word))
            latin_count = len(re.findall(self.LATIN_PATTERN, word))
            return 'ru-RU' if cyrillic_count > latin_count else 'en-US'
        else:
            return current_language or 'ru-RU'
    
    def _merge_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        merged = []
        for segment in segments:
            if len(segment['text'].strip()) < 3 and merged:
                merged[-1]['text'] += ' ' + segment['text']
            elif merged and merged[-1]['language'] == segment['language']:
                merged[-1]['text'] += ' ' + segment['text']
            else:
                merged.append(segment)
        return merged
```

### Kotlin эквивалент (переиспользовать 95%)
```kotlin
class LanguageDetector {
    private val commonEnglishWords = setOf(
        "my", "is", "the", "a", "an", "and", "or", "but", "in", "on", "at",
        "to", "for", "of", "with", "by", "from", "as", "be", "have", "has",
        "had", "do", "does", "did", "will", "would", "could", "should", "may",
        "might", "can", "this", "that", "these", "those", "i", "you", "he",
        "she", "it", "we", "they", "am", "are", "was", "were"
    )
    
    private val cyrillicPattern = Regex("[а-яёА-ЯЁ]")
    private val latinPattern = Regex("[a-zA-Z]")
    
    data class Segment(
        val text: String,
        val language: String, // "ru-RU" or "en-US"
        val confidence: Double = 0.95
    )
    
    fun detectSegments(text: String): List<Segment> {
        // ТОЧНО ТА ЖЕ ЛОГИКА как в Python
        val words = Regex("\\S+|\\s+").findAll(text).map { it.value }.toList()
        val segments = mutableListOf<Segment>()
        var currentSegment = ""
        var currentLanguage: String? = null
        
        for (word in words) {
            val wordStripped = word.trim()
            if (wordStripped.isEmpty()) {
                if (currentSegment.isNotEmpty()) {
                    currentSegment += word
                }
                continue
            }
            
            val wordLanguage = detectWordLanguage(word, wordStripped, currentLanguage)
            
            if (currentLanguage != null && currentLanguage != wordLanguage && currentSegment.trim().isNotEmpty()) {
                segments.add(Segment(
                    text = currentSegment.trim(),
                    language = currentLanguage,
                    confidence = 0.95
                ))
                currentSegment = word
            } else {
                currentSegment += word
            }
            
            currentLanguage = wordLanguage
        }
        
        if (currentSegment.trim().isNotEmpty()) {
            segments.add(Segment(
                text = currentSegment.trim(),
                language = currentLanguage ?: "ru-RU",
                confidence = if (currentLanguage != null) 0.95 else 0.5
            ))
        }
        
        return mergeSegments(segments)
    }
    
    private fun detectWordLanguage(word: String, wordStripped: String, currentLanguage: String?): String {
        val hasCyrillic = cyrillicPattern.containsMatchIn(word)
        val hasLatin = latinPattern.containsMatchIn(word)
        
        return when {
            hasCyrillic && !hasLatin -> "ru-RU"
            hasLatin && !hasCyrillic -> {
                val wordLower = wordStripped.lowercase().trimEnd('.,!?;:')
                if (wordLower in commonEnglishWords || 
                    Regex("[aeiouAEIOU]").containsMatchIn(word) || 
                    wordStripped.length >= 2) {
                    "en-US"
                } else {
                    currentLanguage ?: "en-US"
                }
            }
            hasCyrillic && hasLatin -> {
                val cyrillicCount = cyrillicPattern.findAll(word).count()
                val latinCount = latinPattern.findAll(word).count()
                if (cyrillicCount > latinCount) "ru-RU" else "en-US"
            }
            else -> currentLanguage ?: "ru-RU"
        }
    }
    
    private fun mergeSegments(segments: List<Segment>): List<Segment> {
        val merged = mutableListOf<Segment>()
        for (segment in segments) {
            if (segment.text.trim().length < 3 && merged.isNotEmpty()) {
                val last = merged.last()
                merged[merged.size - 1] = last.copy(text = last.text + " " + segment.text)
            } else if (merged.isNotEmpty() && merged.last().language == segment.language) {
                val last = merged.last()
                merged[merged.size - 1] = last.copy(text = last.text + " " + segment.text)
            } else {
                merged.add(segment)
            }
        }
        return merged
    }
}
```

---

## 2. Voice Manager (voice_manager.py)

### Назначение
Управляет определением голосов и их выбором для языков.

### Данные голосов
```python
VOICE_MAP = {
    'ru-RU': {
        'oksana': 'oksana', 'jane': 'jane', 'omazh': 'omazh', 
        'zahar': 'zahar', 'dasha': 'dasha', 'julia': 'julia',
        'lera': 'lera', 'masha': 'masha', 'marina': 'marina',
        'alexander': 'alexander', 'kirill': 'kirill', 'anton': 'anton',
        'amira': 'amira', 'madi': 'madi'
    },
    'en-US': {
        'john': 'john', 'lea': 'lea', 'brian': 'brian', 'linda': 'linda',
        'amira': 'amira', 'madirus': 'madirus', 'nick': 'nick', 'madi': 'madi',
        'alyss': 'alyss', 'davis': 'davis', 'jordan': 'jordan', 'marina': 'marina'
    }
}

DEFAULT_VOICES = {
    'ru-RU': 'oksana',
    'en-US': 'john'
}
```

### Python код
```python
def get_voice_definitions(self) -> Dict[str, Any]:
    return {
        "ru-RU": {
            "premium": [
                {"id": "oksana", "name": "Оксана", "gender": "female", 
                 "description": "Премиальный женский голос высочайшего качества"},
            ]
        },
        "en-US": {
            "premium": [
                {"id": "amira", "name": "Amira", "gender": "female", 
                 "description": "Premium American female voice"},
                {"id": "madirus", "name": "Madirus", "gender": "male", 
                 "description": "Premium expressive male voice"},
                # ... остальные
            ]
        }
    }
```

### Kotlin эквивалент (100% переиспользование данных)
```kotlin
data class Voice(
    val id: String,
    val name: String,
    val language: String,
    val gender: String,
    val description: String,
    val premium: Boolean = true
)

class VoiceManager {
    private val voices = mapOf(
        "ru-RU" to listOf(
            Voice("oksana", "Оксана", "ru-RU", "female", 
                  "Премиальный женский голос высочайшего качества", true),
            // ... остальные
        ),
        "en-US" to listOf(
            Voice("amira", "Amira", "en-US", "female", 
                  "Premium American female voice", true),
            Voice("madirus", "Madirus", "en-US", "male", 
                  "Premium expressive male voice", true),
            // ... остальные
        )
    )
    
    fun getVoicesForLanguage(language: String): List<Voice> {
        return voices[language] ?: emptyList()
    }
    
    fun getDefaultVoice(language: String): Voice {
        return when (language) {
            "ru-RU" -> voices["ru-RU"]?.first { it.id == "oksana" } 
                ?: throw IllegalArgumentException("Default voice not found")
            "en-US" -> voices["en-US"]?.first { it.id == "john" }
                ?: throw IllegalArgumentException("Default voice not found")
            else -> throw IllegalArgumentException("Unsupported language: $language")
        }
    }
}
```

---

## 3. Text Processor (text_processor.py)

### Назначение
Разбивает длинный текст на управляемые чанки (макс 4000 символов).

### Алгоритм
1. Если текст <= max_length → вернуть как есть
2. Разбить по параграфам (`\n\n`)
3. Для каждого параграфа:
   - Если помещается → добавить к текущему чанку
   - Если не помещается → разбить по предложениям
4. Для длинных предложений → разбить по словам

### Python код (70 строк)
```python
def split_text(text: str, max_length: int = 4000) -> List[str]:
    if len(text) <= max_length:
        return [text]
    
    paragraphs = text.split('\n\n')
    chunks = []
    current_chunk = ""
    
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        
        if len(current_chunk) + len(paragraph) + 2 <= max_length:
            current_chunk += ('\n\n' if current_chunk else '') + paragraph
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            
            if len(paragraph) <= max_length:
                current_chunk = paragraph
            else:
                # Split large paragraph by sentences
                sentences = re.split(r'([.!?]+)', paragraph)
                sentence_chunk = ""
                
                for i in range(0, len(sentences), 2):
                    if i + 1 < len(sentences):
                        sentence = sentences[i] + sentences[i + 1]
                    else:
                        sentence = sentences[i]
                    
                    sentence = sentence.strip()
                    if not sentence:
                        continue
                    
                    if len(sentence_chunk) + len(sentence) + 1 <= max_length:
                        sentence_chunk += (' ' if sentence_chunk else '') + sentence
                    else:
                        if sentence_chunk:
                            chunks.append(sentence_chunk.strip())
                        
                        if len(sentence) > max_length:
                            # Split by words
                            words = sentence.split()
                            word_chunk = ""
                            for word in words:
                                if len(word_chunk) + len(word) + 1 <= max_length:
                                    word_chunk += (' ' if word_chunk else '') + word
                                else:
                                    if word_chunk:
                                        chunks.append(word_chunk.strip())
                                    word_chunk = word
                            sentence_chunk = word_chunk
                        else:
                            sentence_chunk = sentence
                
                current_chunk = sentence_chunk
    
    if current_chunk:
        chunks.append(current_chunk.strip())
    
    return [chunk for chunk in chunks if chunk.strip()]
```

### Kotlin эквивалент (95% переиспользование)
```kotlin
object TextProcessor {
    fun splitText(text: String, maxLength: Int = 4000): List<String> {
        if (text.length <= maxLength) {
            return listOf(text)
        }
        
        val paragraphs = text.split("\n\n")
        val chunks = mutableListOf<String>()
        var currentChunk = ""
        
        for (paragraph in paragraphs) {
            val trimmed = paragraph.trim()
            if (trimmed.isEmpty()) continue
            
            if (currentChunk.length + trimmed.length + 2 <= maxLength) {
                currentChunk += (if (currentChunk.isNotEmpty()) "\n\n" else "") + trimmed
            } else {
                if (currentChunk.isNotEmpty()) {
                    chunks.add(currentChunk.trim())
                }
                
                if (trimmed.length <= maxLength) {
                    currentChunk = trimmed
                } else {
                    // Split by sentences
                    val sentences = Regex("([.!?]+)").split(trimmed)
                    var sentenceChunk = ""
                    
                    for (i in sentences.indices step 2) {
                        val sentence = if (i + 1 < sentences.size) {
                            sentences[i] + sentences[i + 1]
                        } else {
                            sentences[i]
                        }.trim()
                        
                        if (sentence.isEmpty()) continue
                        
                        if (sentenceChunk.length + sentence.length + 1 <= maxLength) {
                            sentenceChunk += (if (sentenceChunk.isNotEmpty()) " " else "") + sentence
                        } else {
                            if (sentenceChunk.isNotEmpty()) {
                                chunks.add(sentenceChunk.trim())
                            }
                            
                            if (sentence.length > maxLength) {
                                // Split by words
                                val words = sentence.split(" ")
                                var wordChunk = ""
                                for (word in words) {
                                    if (wordChunk.length + word.length + 1 <= maxLength) {
                                        wordChunk += (if (wordChunk.isNotEmpty()) " " else "") + word
                                    } else {
                                        if (wordChunk.isNotEmpty()) {
                                            chunks.add(wordChunk.trim())
                                        }
                                        wordChunk = word
                                    }
                                }
                                sentenceChunk = wordChunk
                            } else {
                                sentenceChunk = sentence
                            }
                        }
                    }
                    
                    currentChunk = sentenceChunk
                }
            }
        }
        
        if (currentChunk.isNotEmpty()) {
            chunks.add(currentChunk.trim())
        }
        
        return chunks.filter { it.isNotBlank() }
    }
}
```

---

## 4. Yandex Client (yandex_client.py)

### Назначение
Работа с Yandex SpeechKit API: получение IAM токена и синтез речи.

### Логика IAM токена
1. Проверить кэш (если токен валиден → вернуть)
2. Сгенерировать JWT токен (PS256 алгоритм)
3. Отправить POST запрос на IAM URL
4. Сохранить токен в кэш (expires через 350 секунд)

### Логика синтеза
1. Получить IAM токен
2. Отправить POST запрос на TTS URL с параметрами:
   - text, lang, voice, format, sampleRateHertz, folderId
3. Вернуть аудио байты

### Python код (119 строк)
```python
class YandexClient:
    IAM_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
    TTS_URL = "https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize"
    
    def __init__(self, service_account: Dict[str, Any]):
        self.service_account = service_account
        self._iam_token = None
        self._token_expires = 0
        self.client = httpx.AsyncClient(...)
    
    async def get_iam_token(self) -> str:
        now = int(time.time())
        if self._iam_token and now < self._token_expires:
            return self._iam_token
        
        payload = {
            "aud": self.IAM_URL,
            "iss": self.service_account["service_account_id"],
            "iat": now,
            "exp": now + 360
        }
        
        encoded_jwt = jwt.encode(
            payload,
            self.service_account["private_key"],
            algorithm="PS256",
            headers={"kid": self.service_account["id"]}
        )
        
        response = await self.client.post(
            self.IAM_URL,
            headers={"Content-Type": "application/json"},
            json={"jwt": encoded_jwt},
            timeout=10.0
        )
        response.raise_for_status()
        
        result = response.json()
        self._iam_token = result["iamToken"]
        self._token_expires = now + 350
        return self._iam_token
    
    async def synthesize(self, text: str, voice: str, language: str, 
                        format: str, sample_rate: str, folder_id: str, 
                        iam_token: str) -> bytes:
        headers = {
            "Authorization": f"Bearer {iam_token}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        data = {
            "text": text,
            "lang": language,
            "voice": voice,
            "format": format,
            "sampleRateHertz": sample_rate,
            "folderId": folder_id
        }
        
        response = await self.client.post(
            self.TTS_URL,
            headers=headers,
            data=data,
            timeout=60.0
        )
        
        if response.status_code != 200:
            raise Exception(f"TTS API error: {response.status_code}")
        
        return response.content
```

### Kotlin эквивалент (80% переиспользование логики)
См. `ANDROID_IMPLEMENTATION_TEMPLATE.md` раздел "Yandex Client"

---

## 5. Config (config.py)

### Назначение
Управление конфигурацией: пути, загрузка service account.

### Python код
```python
class Config:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.audio_dir = base_dir / "audio_files"
        self.service_account = self._load_service_account()
    
    def _load_service_account(self) -> Dict[str, Any]:
        config_path = self.base_dir / "service_account_key.json"
        if not config_path.exists():
            config_path = self.base_dir.parent / "service_account_key.json"
        
        with open(config_path, 'r') as f:
            return json.load(f)
```

### Kotlin эквивалент
```kotlin
data class ServiceAccount(
    val serviceAccountId: String,
    val privateKey: String,
    val id: String,
    val folderId: String
)

class Config(private val context: Context) {
    val audioDir: File
        get() = context.getExternalFilesDir(Environment.DIRECTORY_MUSIC)
            ?: context.filesDir.resolve("audio")
    
    fun loadServiceAccount(): ServiceAccount {
        val configFile = File(context.filesDir, "service_account_key.json")
            .takeIf { it.exists() }
            ?: File(context.filesDir.parent, "service_account_key.json")
        
        return Json.decodeFromString<ServiceAccount>(configFile.readText())
    }
}
```

---

## 📝 Важные замечания

1. **Алгоритмы идентичны** - можно копировать логику напрямую
2. **Структуры данных** - адаптировать под Kotlin (data classes)
3. **Асинхронность** - Python async/await → Kotlin coroutines
4. **Ошибки** - та же обработка, но Kotlin exceptions

---

**Использование:** Скопируй этот файл в промпт для AI агента вместе с `AI_AGENT_PROMPT.md`

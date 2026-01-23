# 📝 Шаблоны кода для Android Kotlin

## 🎯 Назначение
Готовые шаблоны кода для каждого компонента Android приложения.

---

## 1. Yandex Client (Retrofit)

### API Интерфейсы
```kotlin
interface YandexIAMApi {
    @POST("iam/v1/tokens")
    suspend fun getIamToken(
        @Body request: IamTokenRequest
    ): IamTokenResponse
}

interface YandexTTSApi {
    @POST("speech/v1/tts:synthesize")
    @Streaming
    suspend fun synthesize(
        @Header("Authorization") token: String,
        @Field("text") text: String,
        @Field("lang") language: String,
        @Field("voice") voice: String,
        @Field("format") format: String,
        @Field("sampleRateHertz") sampleRate: String,
        @Field("folderId") folderId: String
    ): ResponseBody
}

data class IamTokenRequest(val jwt: String)
data class IamTokenResponse(val iamToken: String)
```

### Репозиторий
```kotlin
class TTSRepository(
    private val iamApi: YandexIAMApi,
    private val ttsApi: YandexTTSApi,
    private val jwtGenerator: JwtGenerator,
    private val folderId: String
) {
    private var cachedToken: String? = null
    private var tokenExpires: Long = 0
    
    suspend fun synthesize(
        text: String,
        voice: String,
        language: String,
        format: String = "mp3",
        sampleRate: String = "48000"
    ): Result<ByteArray> {
        return try {
            val token = getIamToken()
            val response = ttsApi.synthesize(
                token = "Bearer $token",
                text = text,
                language = language,
                voice = voice,
                format = format,
                sampleRate = sampleRate,
                folderId = folderId
            )
            
            if (response.isSuccessful) {
                Result.success(response.body()?.byteStream()?.readBytes() ?: ByteArray(0))
            } else {
                Result.failure(Exception("TTS API error: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
    
    private suspend fun getIamToken(): String {
        val now = System.currentTimeMillis() / 1000
        if (cachedToken != null && now < tokenExpires) {
            return cachedToken!!
        }
        
        val jwt = jwtGenerator.generateJWT()
        val response = iamApi.getIamToken(IamTokenRequest(jwt))
        
        cachedToken = response.iamToken
        tokenExpires = now + 350
        
        return cachedToken!!
    }
}
```

---

## 2. JWT Generator

```kotlin
class JwtGenerator(
    private val serviceAccount: ServiceAccount
) {
    private val iamUrl = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
    
    fun generateJWT(): String {
        val now = System.currentTimeMillis() / 1000
        
        return Jwts.builder()
            .setAudience(iamUrl)
            .setIssuer(serviceAccount.serviceAccountId)
            .setIssuedAt(Date(now * 1000))
            .setExpiration(Date((now + 360) * 1000))
            .setHeaderParam("kid", serviceAccount.id)
            .signWith(
                Keys.hmacShaKeyFor(serviceAccount.privateKey.toByteArray()),
                SignatureAlgorithm.PS256
            )
            .compact()
    }
}
```

---

## 3. Room Database

### Entity
```kotlin
@Entity(tableName = "audio_files")
data class AudioFile(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0,
    val filename: String,
    val filePath: String,
    val size: Long,
    val duration: Int? = null,
    val voice: String,
    val language: String,
    val createdAt: Long = System.currentTimeMillis()
)
```

### DAO
```kotlin
@Dao
interface AudioFileDao {
    @Query("SELECT * FROM audio_files ORDER BY createdAt DESC")
    fun getAllFiles(): Flow<List<AudioFile>>
    
    @Insert
    suspend fun insertFile(file: AudioFile): Long
    
    @Delete
    suspend fun deleteFile(file: AudioFile)
    
    @Query("DELETE FROM audio_files WHERE createdAt < :timestamp")
    suspend fun deleteOldFiles(timestamp: Long)
}
```

### Database
```kotlin
@Database(entities = [AudioFile::class], version = 1)
abstract class AppDatabase : RoomDatabase() {
    abstract fun audioFileDao(): AudioFileDao
    
    companion object {
        @Volatile
        private var INSTANCE: AppDatabase? = null
        
        fun getDatabase(context: Context): AppDatabase {
            return INSTANCE ?: synchronized(this) {
                val instance = Room.databaseBuilder(
                    context.applicationContext,
                    AppDatabase::class.java,
                    "premium_tts_database"
                ).build()
                INSTANCE = instance
                instance
            }
        }
    }
}
```

---

## 4. Audio Player

```kotlin
class AudioPlayer {
    private var mediaPlayer: MediaPlayer? = null
    
    fun playAudio(filePath: String, onComplete: () -> Unit = {}) {
        stop()
        
        mediaPlayer = MediaPlayer().apply {
            try {
                setDataSource(filePath)
                prepare()
                setOnCompletionListener {
                    stop()
                    onComplete()
                }
                start()
            } catch (e: Exception) {
                Log.e("AudioPlayer", "Error playing audio", e)
                stop()
            }
        }
    }
    
    fun pause() {
        mediaPlayer?.pause()
    }
    
    fun resume() {
        mediaPlayer?.start()
    }
    
    fun stop() {
        mediaPlayer?.release()
        mediaPlayer = null
    }
    
    fun getCurrentPosition(): Int = mediaPlayer?.currentPosition ?: 0
    fun getDuration(): Int = mediaPlayer?.duration ?: 0
    fun isPlaying(): Boolean = mediaPlayer?.isPlaying ?: false
}
```

---

## 5. File Manager

```kotlin
class FileManager(private val context: Context) {
    private val audioDir: File
        get() = context.getExternalFilesDir(Environment.DIRECTORY_MUSIC)
            ?: context.filesDir.resolve("audio").apply { mkdirs() }
    
    fun saveAudio(filename: String, audioData: ByteArray): File {
        val file = File(audioDir, filename)
        file.writeBytes(audioData)
        return file
    }
    
    fun getAudioFiles(): List<File> {
        return audioDir.listFiles()
            ?.filter { it.extension in listOf("mp3", "ogg", "wav") }
            ?.sortedByDescending { it.lastModified() }
            ?: emptyList()
    }
    
    fun deleteAudioFile(filename: String): Boolean {
        return File(audioDir, filename).delete()
    }
    
    fun generateFilename(language: String, voice: String, format: String): String {
        val timestamp = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.getDefault())
            .format(Date())
        val extension = when (format) {
            "oggopus" -> "ogg"
            "lpcm" -> "wav"
            else -> "mp3"
        }
        val langPrefix = if (language == "mixed") "MIXED" else 
            if (language == "ru-RU") "RU" else "EN"
        
        return "${langPrefix}_${voice}_${timestamp}.$extension"
    }
}
```

---

## 6. ViewModel (Synthesis)

```kotlin
class SynthesisViewModel(
    private val repository: TTSRepository,
    private val fileManager: FileManager,
    private val audioFileDao: AudioFileDao,
    private val languageDetector: LanguageDetector,
    private val textProcessor: TextProcessor
) : ViewModel() {
    
    private val _synthesisState = MutableStateFlow<SynthesisState>(SynthesisState.Idle)
    val synthesisState: StateFlow<SynthesisState> = _synthesisState
    
    fun synthesize(text: String, voice: Voice, language: String) {
        viewModelScope.launch {
            _synthesisState.value = SynthesisState.Loading
            
            try {
                val segments = if (language == "mixed") {
                    languageDetector.detectSegments(text)
                } else {
                    textProcessor.splitText(text).map { 
                        LanguageDetector.Segment(it, language) 
                    }
                }
                
                val audioChunks = segments.map { segment ->
                    repository.synthesize(
                        text = segment.text,
                        voice = voice.id,
                        language = segment.language
                    ).getOrThrow()
                }
                
                // Combine chunks (if multiple)
                val finalAudio = if (audioChunks.size == 1) {
                    audioChunks[0]
                } else {
                    // Combine logic (simplified)
                    audioChunks.reduce { acc, bytes -> acc + bytes }
                }
                
                val filename = fileManager.generateFilename(
                    language, voice.id, "mp3"
                )
                val file = fileManager.saveAudio(filename, finalAudio)
                
                // Save to database
                audioFileDao.insertFile(
                    AudioFile(
                        filename = filename,
                        filePath = file.absolutePath,
                        size = file.length(),
                        voice = voice.id,
                        language = language
                    )
                )
                
                _synthesisState.value = SynthesisState.Success(file)
            } catch (e: Exception) {
                _synthesisState.value = SynthesisState.Error(e.message ?: "Unknown error")
            }
        }
    }
}

sealed class SynthesisState {
    object Idle : SynthesisState()
    object Loading : SynthesisState()
    data class Success(val file: File) : SynthesisState()
    data class Error(val message: String) : SynthesisState()
}
```

---

## 7. Compose UI (Main Screen)

```kotlin
@Composable
fun MainScreen(
    viewModel: MainViewModel,
    onVoiceSelected: (Voice) -> Unit
) {
    val voices by viewModel.voices.collectAsState()
    val selectedVoice by viewModel.selectedVoice.collectAsState()
    
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp)
    ) {
        Text(
            text = "Выберите голос",
            style = MaterialTheme.typography.headlineMedium,
            modifier = Modifier.padding(bottom = 16.dp)
        )
        
        LazyVerticalGrid(
            columns = GridCells.Fixed(2),
            contentPadding = PaddingValues(8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(voices) { voice ->
                VoiceCard(
                    voice = voice,
                    isSelected = voice.id == selectedVoice?.id,
                    onClick = { onVoiceSelected(voice) }
                )
            }
        }
    }
}

@Composable
fun VoiceCard(
    voice: Voice,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable { onClick() },
        colors = CardDefaults.cardColors(
            containerColor = if (isSelected) 
                MaterialTheme.colorScheme.primaryContainer
            else 
                MaterialTheme.colorScheme.surface
        )
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = voice.name,
                style = MaterialTheme.typography.headlineSmall
            )
            Text(
                text = voice.gender,
                style = MaterialTheme.typography.bodyMedium
            )
        }
    }
}
```

---

## 8. Dependency Injection (Hilt)

```kotlin
@Module
@InstallIn(SingletonComponent::class)
object AppModule {
    @Provides
    @Singleton
    fun provideRetrofit(): Retrofit {
        return Retrofit.Builder()
            .baseUrl("https://tts.api.cloud.yandex.net/")
            .addConverterFactory(GsonConverterFactory.create())
            .client(OkHttpClient.Builder().build())
            .build()
    }
    
    @Provides
    @Singleton
    fun provideYandexIAMApi(retrofit: Retrofit): YandexIAMApi {
        return retrofit.create(YandexIAMApi::class.java)
    }
    
    @Provides
    @Singleton
    fun provideYandexTTSApi(retrofit: Retrofit): YandexTTSApi {
        return retrofit.create(YandexTTSApi::class.java)
    }
    
    @Provides
    @Singleton
    fun provideJwtGenerator(@ApplicationContext context: Context): JwtGenerator {
        val config = Config(context)
        return JwtGenerator(config.loadServiceAccount())
    }
    
    @Provides
    @Singleton
    fun provideTTSRepository(
        iamApi: YandexIAMApi,
        ttsApi: YandexTTSApi,
        jwtGenerator: JwtGenerator,
        @ApplicationContext context: Context
    ): TTSRepository {
        val config = Config(context)
        return TTSRepository(iamApi, ttsApi, jwtGenerator, config.folderId)
    }
}
```

---

## 📝 Использование

Скопируй нужные шаблоны и адаптируй под свой проект. Все шаблоны готовы к использованию и следуют лучшим практикам Android разработки.

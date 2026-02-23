# Стратегия тестирования PremiumTTS

Документ описывает критические пути, уязвимые места и как тесты помогают находить баги и краши.

---

## Критические пути (что ломается чаще всего)

| Путь | Риск | Тесты | Как проверить вручную |
|------|------|-------|------------------------|
| **Синтез → API → Сохранение** | Сеть, ключи, таймаут | TTSRepositoryTest, SynthesisViewModelTest | Включить/выключить Wi‑Fi, неверные ключи |
| **Длинный текст → Чанки → Объединение** | Потеря данных, OOM | TextProcessorTest, AudioChunkUtilsTest, SynthesisViewModelTest | Текст > 4000 символов |
| **История → Воспроизведение** | Файл удалён | HistoryViewModelTest | Удалить файл вручную, нажать Play |
| **Читалка → Подсветка → Авточтение** | Расcинхрон индекса, зависание состояния | ReaderViewModelTest (план), BookParserTest, TextSegmenterTest | Запустить книгу, проверить авто‑переход и подсветку |
| **Share / Save** | FileProvider, права | FileManagerTest (instrumented) | Поделиться, сохранить в Загрузки |
| **Валидация ввода** | Пустой текст, нет голоса | SynthesisViewModelTest, TTSRepositoryTest | Пустое поле, не выбрать голос |

---

## Покрытие тестами

### Unit-тесты (JVM, без устройства)

| Модуль | Что проверяют | Баги, которые ловят |
|--------|---------------|---------------------|
| **SynthesisViewModelTest** | Валидация (пустой текст, TEXT_TOO_LONG, нет голоса), setText/setVoice/setAudioQuality, объединение чанков, ошибка API 401 | Краш при пустом тексте, потеря чанков, неверное сообщение об ошибке |
| **HistoryViewModelTest** | exportAudioFile, saveToDownloads | Share/Save не вызываются |
| **TTSRepositoryTest** | Валидация, 401/403/429, UnknownHost, SocketTimeout | Неверная обработка сетевых ошибок |
| **TextProcessorTest** | splitText, cleanText, isTextTooLong, границы | Чанки > maxLength, потеря текста |
| **BookParserTest / BookParserIntegrationTest** | EPUB/FB2/TXT/HTML парсинг, edge cases, производительность | Ошибки импорта книг, пустой контент, битые файлы |
| **TextSegmenterTest** | Разбиение на предложения, индексация, context | Неверная подсветка текущего сегмента |
| **AudioChunkUtilsTest** | concatenate | Неверное объединение MP3 |
| **ErrorMessagesTest** | Константы | Разные сообщения в разных местах |
| **ConfigReaderTest** | isConfigured | Краш при отсутствии ключей |
| **AudioQualityTest** | Enum, fromDisplayName | NPE при неизвестном качестве |

### Instrumented-тесты (эмулятор/устройство)

| Модуль | Что проверяют | Баги, которые ловят |
|--------|---------------|---------------------|
| **TTSRepositoryRealApiTest** | Реальный API: успех, 401, длинный текст, таймаут | Неверная обработка ошибок API, краш при длинном тексте |
| **FileManagerTest** | saveAudio, saveToDownloads, share | FileProvider, MediaStore, права |
| **NotificationHelperTest** | Уведомления | Краш при показе уведомления |

---

## Уязвимые места (где искать баги)

1. **SynthesisViewModel.synthesize()**
   - Ошибка в середине цикла чанков → `isProcessing` может зависнуть
   - Ошибка БД при insert → логируем, но не прерываем
   - `audioChunks` пустой после цикла → EMPTY_AUDIO

2. **HistoryViewModel.syncWithFileSystem()**
   - Дубликаты при гонке (проверка getAudioFileByFilename)
   - Файл удалён с диска, но запись в БД осталась

3. **HistoryScreen / SynthesisScreen**
   - Файл не существует → проверка `File.exists()` перед Play
   - Ошибка в uiState.error → Snackbar должен показаться

4. **ReaderViewModel / ReaderScreen**
   - `togglePlayPause()` при синтезе/паузе/воспроизведении
   - `onComplete` авто‑переход к следующему предложению
   - long press «читать с этого предложения» и `jumpToSegment()`
   - корректность `playbackSpeed` (1.0x/1.25x/1.5x) и ETA
   - `seekBackward/seekForward` (±10с) не выходят за границы трека

5. **FileManager.saveToDownloads()**
   - Android 10+ vs старые версии (MediaStore vs Environment)
   - Нет прав на запись в Загрузки

6. **PlayerScreen**
   - Воспроизведение несуществующего файла → краш AudioPlayer

---

## Запуск тестов

```bash
# Все unit-тесты (без устройства)
./gradlew testDebugUnitTest

# Конкретные классы
./gradlew testDebugUnitTest --tests "com.example.premiumtts.ui.viewmodel.SynthesisViewModelTest"
./gradlew testDebugUnitTest --tests "com.example.premiumtts.domain.processor.TextProcessorTest"
./gradlew testDebugUnitTest --tests "com.example.premiumtts.domain.parser.BookParserIntegrationTest"
./gradlew testDebugUnitTest --tests "com.example.premiumtts.domain.processor.TextSegmenterTest"

# Instrumented (нужен эмулятор)
./gradlew connectedDebugAndroidTest
```

---

## Добавление новых тестов

При добавлении логики проверяйте:

1. **Валидация** — пустые/null значения, границы (0, MAX, MAX+1)
2. **Ошибки** — сеть, API, IO, таймаут
3. **Состояние** — isProcessing сбрасывается, результат не «залипает»
4. **Edge cases** — длинный текст, много чанков, файл не найден
5. **Reader UX** — play/pause/resume, авто‑переход, long press start, скорость, seek ±10с

---

## Тест реального API (Yandex SpeechKit)

**Файл:** `app/src/androidTest/.../TTSRepositoryRealApiTest.kt`

Вызывает **настоящий** Yandex SpeechKit API (не моки). Критичные тесты:
- **synthesizeWithInvalidCredentialsReturnsAuthError** — неверные ключи → 401, сообщение AUTH
- **synthesizeWithTextNearApiLimitReturnsAudio** — текст ~4000 символов → успех
- **synthesizeWithVeryLongTextReturnsError** — текст 50k+ символов → failure (лимит API)
- **synthesizeWithShortTimeoutReturnsTimeoutError** — таймаут 1ms → TIMEOUT/NETWORK

Требует:
- Ключи в `local.properties` (см. KEYS_SETUP.md)
- Build → Rebuild Project после добавления ключей
- Эмулятор или устройство с интернетом

```bash
# Запустить instrumented-тесты (включая реальный API)
./gradlew connectedDebugAndroidTest

# Только тест реального API
./gradlew connectedDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=com.example.premiumtts.data.repository.TTSRepositoryRealApiTest
```

Если ключи не настроены — тест **пропускается** (assumeTrue), остальные тесты выполняются.

---

## Известные ограничения

- **syncWithFileSystem** — unit-тесты с coEvery для suspend getAudioFileByFilename падают на JVM; логика проверяется вручную или instrumented
- **Compose UI** — нет автоматических UI-тестов; проверка Snackbar, кнопок — вручную

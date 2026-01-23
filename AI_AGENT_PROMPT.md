# 🤖 Промпт для AI агента: Создание Android Kotlin версии

## 📋 Инструкция для AI агента

Ты - опытный Android разработчик на Kotlin. Тебе нужно создать Android приложение на основе Python проекта PremiumTTS.

## 🎯 Задача

Создать полнофункциональное Android приложение на Kotlin, которое:
1. Использует логику из Python проекта (см. `MODULE_LOGIC_REFERENCE.md`)
2. Имеет нативный Android UI (Jetpack Compose)
3. Работает с Yandex SpeechKit API
4. Сохраняет историю в Room Database
5. Воспроизводит аудио через MediaPlayer

## 📁 Структура проекта

Создай Android проект со следующей структурой:

```
app/src/main/java/com/premiumtts/
├── ui/
│   ├── MainActivity.kt
│   ├── SynthesisActivity.kt
│   ├── HistoryActivity.kt
│   └── fragments/
├── domain/
│   ├── detector/LanguageDetector.kt
│   ├── processor/TextProcessor.kt
│   └── manager/VoiceManager.kt
├── data/
│   ├── api/YandexTTSApi.kt
│   ├── repository/TTSRepository.kt
│   └── local/database/
└── util/
    ├── JwtGenerator.kt
    └── AudioPlayer.kt
```

## 🔄 Что переиспользовать из Python

### 1. LanguageDetector (95% переиспользование)
- **Файл:** `MODULE_LOGIC_REFERENCE.md` раздел 1
- **Действие:** Скопировать алгоритм определения языка
- **Адаптация:** Python → Kotlin синтаксис, но логика идентична

### 2. VoiceManager (100% переиспользование данных)
- **Файл:** `MODULE_LOGIC_REFERENCE.md` раздел 2
- **Действие:** Использовать те же данные о голосах
- **Адаптация:** Создать data class Voice, использовать те же ID и имена

### 3. TextProcessor (95% переиспользование)
- **Файл:** `MODULE_LOGIC_REFERENCE.md` раздел 3
- **Действие:** Скопировать алгоритм разбиения текста
- **Адаптация:** Python → Kotlin синтаксис

### 4. Yandex Client (80% переиспользование логики)
- **Файл:** `MODULE_LOGIC_REFERENCE.md` раздел 4
- **Действие:** Использовать логику получения токена и синтеза
- **Адаптация:** httpx → Retrofit, async/await → coroutines

## 🆕 Что создать заново

### 1. UI (Jetpack Compose)
- Главный экран с выбором голоса
- Экран синтеза с вводом текста
- Экран истории с списком файлов
- Плеер для воспроизведения

### 2. Room Database
- Entity: AudioFile
- DAO: AudioFileDao
- Database: AppDatabase

### 3. Retrofit API
- Интерфейсы для Yandex API
- Репозиторий для работы с API

### 4. Android специфичное
- Permissions (WRITE_EXTERNAL_STORAGE)
- FileManager для работы с файлами
- AudioPlayer для воспроизведения

## 📦 Зависимости

Используй следующие зависимости (см. `ANDROID_KOTLIN_ANALYSIS.md`):

```kotlin
// Compose
implementation("androidx.compose.ui:ui")
implementation("androidx.compose.material3:material3")

// Retrofit
implementation("com.squareup.retrofit2:retrofit:2.9.0")
implementation("com.squareup.retrofit2:converter-gson:2.9.0")

// Room
implementation("androidx.room:room-runtime:2.6.1")
implementation("androidx.room:room-ktx:2.6.1")

// JWT
implementation("io.jsonwebtoken:jjwt-api:0.12.3")

// Coroutines
implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.7.3")
```

## ✅ Требования

1. **Архитектура:** Clean Architecture (UI → Domain → Data)
2. **UI:** Jetpack Compose
3. **Асинхронность:** Kotlin Coroutines
4. **БД:** Room Database
5. **HTTP:** Retrofit + OkHttp
6. **Стиль кода:** Kotlin conventions, data classes, sealed classes для Result

## 📝 Примеры кода

См. `ANDROID_IMPLEMENTATION_TEMPLATE.md` для примеров реализации каждого компонента.

## 🎯 Критерии успеха

Приложение должно:
- ✅ Определять язык в смешанном тексте (как в Python)
- ✅ Синтезировать речь через Yandex API
- ✅ Сохранять файлы локально
- ✅ Показывать историю синтезов
- ✅ Воспроизводить аудио
- ✅ Работать офлайн (кэширование)

## 🚀 Начни с:

1. Создай структуру проекта
2. Реализуй Domain слой (LanguageDetector, VoiceManager, TextProcessor)
3. Реализуй Data слой (Retrofit API, Repository, Room)
4. Реализуй UI слой (Compose экраны)
5. Интегрируй все компоненты

## 📚 Референсы

- `MODULE_LOGIC_REFERENCE.md` - логика всех модулей Python
- `ANDROID_KOTLIN_ANALYSIS.md` - анализ архитектуры Android
- `ANDROID_IMPLEMENTATION_TEMPLATE.md` - шаблоны кода

---

**ВАЖНО:** Используй логику из Python проекта, но адаптируй под Android/Kotlin. Не изобретай велосипед - алгоритмы уже работают в Python версии!

# 🎯 ПЛАН УЛУЧШЕНИЯ ЧИТАЛКИ

## Цель: Production-Ready Reader Module

### Текущее состояние:
- ✅ 109/109 тестов проходят (+9 integration тестов)
- ✅ Базовая функциональность работает
- ✅ Timber logging добавлен
- ✅ Integration тесты с реальными файлами
- ⚠️ 804 строки кода нуждаются в рефакторинге
- ⚠️ Нет обработки ошибок в UI

---

## 📋 ПЛАН ДЕЙСТВИЙ (по приоритетам)

### ✅ PHASE 1: Инфраструктура (ГОТОВО - 17 фев 2026)
**Цель:** Добавить инструменты для разработки

- [x] **1.1 Timber для логирования**
  - ✅ Dependency: `timber:5.0.1` добавлен
  - ✅ Setup в Application класс (PremiumTTSApplication)
  - ✅ Logging во всех парсерах (TXT, FB2, EPUB, HTML)
  - ✅ Logging в ReaderViewModel
  - ✅ Debug tree для development
  - ⏳ Release tree для Crashlytics (заготовка готова)

- [ ] **1.2 Detekt для code quality** (опционально)
  - Static analysis
  - Code smells detection
  - Автоматические фиксы

**Результат:**
- Commit: ba41081 - "feat: Add Timber logging framework - Phase 1 complete"
- Все 100 тестов проходят
- Лучшая отладка в development режиме

---

### ✅ PHASE 2: Тестирование (ГОТОВО - 17 фев 2026)
**Цель:** 80%+ покрытие читалки тестами

#### 2.1 Unit Tests
- [x] **BookParser edge cases** ✅
  - ✅ Большие файлы (large.txt - benchmark тест)
  - ✅ Битые EPUB/FB2 файлы (invalid.fb2)
  - ✅ Пустые файлы (empty.txt)
  - ✅ Файлы со специальными символами (utf16.txt)
  - ✅ Очень длинные строки без переносов
  - ✅ Эмодзи тест

- [ ] **TextSegmenter edge cases** (20 мин)
  - Текст без знаков препинания
  - Очень длинные предложения (>1000 символов)
  - Специальные символы, эмодзи
  - Многоязычный текст (русский + английский)

- [ ] **ReaderViewModel tests** (30 мин)
  - Тестирование всех state transitions
  - Error scenarios
  - Coroutine testing

#### 2.2 Integration Tests
- [x] **Real EPUB/FB2 файлы** ✅
  - ✅ Реальный FB2: simple.fb2 с метаданными и 2 главами
  - ✅ Реальный EPUB: simple.epub с валидной структурой
  - ✅ Тесты импорта на реальных данных
  - ✅ Performance бенчмарк (все форматы <2 сек)
  - ✅ 9 новых integration тестов

**Результат Phase 2:**
- ✅ Создана папка app/src/test/resources/books/
- ✅ 6 тестовых файлов (simple.fb2, simple.epub, invalid.fb2, large.txt, empty.txt, utf16.txt)
- ✅ BookParserIntegrationTest.kt - 9 integration тестов
- ✅ Найден и задокументирован баг: FB2 без валидного контента возвращает Error
- ✅ Все тесты проходят: 109/109 (было 100/100)

---

### 🟢 PHASE 3: Рефакторинг кода (2-3 часа)
**Цель:** Упростить и сделать прозрачнее

#### 3.1 ReaderViewModel (258 строк → split)
**Проблема:** Слишком много ответственности

**Решение:** Разделить на Use Cases
```kotlin
// Вместо одного большого ViewModel:
class ReaderViewModel(
    private val importBookUseCase: ImportBookUseCase,
    private val openBookUseCase: OpenBookUseCase,
    private val playTextUseCase: PlayTextUseCase,
    private val saveProgressUseCase: SaveProgressUseCase
)

// Use Cases отдельно:
class ImportBookUseCase(bookDao, parser, segmenter)
class OpenBookUseCase(bookDao, segmenter)
class PlayTextUseCase(ttsRepository)
class SaveProgressUseCase(bookDao)
```

**Результат:**
- ViewModel: ~100 строк (вместо 258)
- 4 Use Case: по ~30-50 строк каждый
- Легко тестировать отдельно

#### 3.2 ReaderScreen (320 строк → compose modules)
**Проблема:** Один большой composable

**Решение:** Разбить на маленькие компоненты
```kotlin
@Composable
fun ReaderScreen() {
    when (state) {
        is ReaderUiState.BookList -> BookListScreen()
        is ReaderUiState.Reading -> ReadingScreen()
        is ReaderUiState.Loading -> LoadingScreen()
        is ReaderUiState.Error -> ErrorScreen()
    }
}

// Маленькие модули:
@Composable private fun BookListScreen() { /* 50 строк */ }
@Composable private fun ReadingScreen() { /* 80 строк */ }
@Composable private fun BookCard() { /* 30 строк */ }
@Composable private fun ReaderControls() { /* 40 строк */ }
```

#### 3.3 BookParser - обработка ошибок
**Добавить:**
- Валидация файлов перед парсингом
- Graceful degradation (если нет метаданных - продолжаем)
- Детальные error messages
- Retry mechanism

---

### 🔵 PHASE 4: UX Улучшения (1-2 часа)
**Цель:** Сделать UI продвинутым

#### 4.1 Loading States
- [ ] Skeleton screens при загрузке
- [ ] Прогресс-бар при импорте больших файлов
- [ ] Shimmer effect для списка книг

#### 4.2 Error Handling
- [ ] User-friendly error messages
- [ ] Retry buttons
- [ ] Fallback для битых файлов

#### 4.3 Advanced Features
- [ ] Сохранение позиции чтения (уже есть в БД)
- [ ] Закладки
- [ ] Настройка шрифта/размера
- [ ] Ночная тема
- [ ] Скорость воспроизведения TTS

---

### 🟣 PHASE 5: Performance (1 час)
**Цель:** Оптимизация для больших книг

#### 5.1 Lazy Loading
- [ ] Pagination для длинных книг
- [ ] Виртуализация текста (не грузить всё в память)

#### 5.2 Caching
- [ ] Кеш распарсенных книг
- [ ] Кеш TTS аудио для частых фраз

#### 5.3 Background Processing
- [ ] WorkManager для импорта больших файлов
- [ ] Notification о прогрессе

---

## 📊 МЕТРИКИ УСПЕХА

### До рефакторинга:
- Строк кода: 804
- Test coverage: ~60%
- Файлы: 6 больших
- Логирование: `println`
- Error handling: базовое

### После рефакторинга:
- Строк кода: ~900 (но лучше структурированы)
- Test coverage: 80%+
- Файлы: 15-20 маленьких модулей
- Логирование: Timber с levels
- Error handling: полное

---

## 🎯 НАЧИНАЕМ С...

**ШАГ 1: Timber** (5 минут)
- Самое простое
- Сразу поможет в отладке

**ШАГ 2: Edge Case Tests** (30 минут)  
- Найдём реальные баги

**ШАГ 3: Split ViewModel** (1 час)
- Самое важное для maintainability

---

## 📝 TRACKING

Используем GitHub Issues или локальный TODO.md для трекинга прогресса.
После каждого этапа - коммит с тестами!

**Девиз:** "Маленькие шаги, частые коммиты, всегда работающий код" ✅

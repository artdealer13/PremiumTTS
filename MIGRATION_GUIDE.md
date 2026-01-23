# 📋 Руководство по миграции Python → Android Kotlin

## 🎯 Цель
Создать Android приложение на Kotlin, используя логику из Python проекта.

## 📁 Структура файлов для AI агента

1. **MODULE_LOGIC_REFERENCE.md** - Логика всех модулей Python (для переиспользования)
2. **ANDROID_IMPLEMENTATION_TEMPLATE.md** - Шаблоны кода для Android
3. **AI_AGENT_PROMPT.md** - Промпт для AI агента
4. **API_REFERENCE.md** - Справочник по Yandex API

## 🔄 Процесс миграции

### Шаг 1: Изучить логику
- Прочитать `MODULE_LOGIC_REFERENCE.md`
- Понять алгоритмы и структуры данных

### Шаг 2: Создать Android проект
- Использовать шаблоны из `ANDROID_IMPLEMENTATION_TEMPLATE.md`
- Следовать структуре из `ANDROID_KOTLIN_ANALYSIS.md`

### Шаг 3: Перенести логику
- Domain слой: 90-95% переиспользование
- Data слой: 60-80% переиспользование
- UI слой: 0% (новое)

## ✅ Чеклист миграции

- [ ] LanguageDetector.kt (переиспользовать логику)
- [ ] VoiceManager.kt (переиспользовать данные)
- [ ] TextProcessor.kt (переиспользовать логику)
- [ ] YandexTTSApi.kt (Retrofit интерфейс)
- [ ] JwtGenerator.kt (JWT токены)
- [ ] TTSRepository.kt (бизнес-логика)
- [ ] Room Database (хранение файлов)
- [ ] UI экраны (Compose)
- [ ] Navigation
- [ ] Permissions
- [ ] Тесты

## 📝 Использование

1. Открой `AI_AGENT_PROMPT.md` - скопируй промпт
2. Открой `MODULE_LOGIC_REFERENCE.md` - приложи к промпту
3. Открой `ANDROID_IMPLEMENTATION_TEMPLATE.md` - для примеров
4. Дай AI агенту - он создаст Android проект

# 🤖 Как использовать файлы для AI агента

## 📁 Созданные файлы

1. **MIGRATION_GUIDE.md** - Общее руководство по миграции
2. **MODULE_LOGIC_REFERENCE.md** - Полная логика всех модулей Python (для переиспользования)
3. **AI_AGENT_PROMPT.md** - Готовый промпт для AI агента
4. **ANDROID_IMPLEMENTATION_TEMPLATE.md** - Шаблоны кода для Android

## 🚀 Как использовать

### Вариант 1: Полный промпт (рекомендуется)

1. Открой `AI_AGENT_PROMPT.md`
2. Скопируй весь текст
3. Добавь в конец:
   ```
   Референсы:
   - MODULE_LOGIC_REFERENCE.md (приложен ниже)
   - ANDROID_IMPLEMENTATION_TEMPLATE.md (приложен ниже)
   ```
4. Открой `MODULE_LOGIC_REFERENCE.md` - скопируй весь файл
5. Открой `ANDROID_IMPLEMENTATION_TEMPLATE.md` - скопируй весь файл
6. Вставь все в один промпт для AI агента
7. Отправь AI агенту

### Вариант 2: Пошагово

1. **Шаг 1:** Дай AI агенту `AI_AGENT_PROMPT.md`
2. **Шаг 2:** Когда агент спросит про логику - дай `MODULE_LOGIC_REFERENCE.md`
3. **Шаг 3:** Когда агент спросит про примеры - дай `ANDROID_IMPLEMENTATION_TEMPLATE.md`

### Вариант 3: Через файлы

1. Загрузи все 4 файла в контекст AI агента
2. Скажи: "Создай Android проект используя эти файлы"
3. Агент сам прочитает все файлы и создаст проект

## 📝 Пример промпта

```
Ты - опытный Android разработчик на Kotlin.

Задача: Создать Android приложение PremiumTTS на основе Python проекта.

Инструкции: см. AI_AGENT_PROMPT.md
Логика модулей: см. MODULE_LOGIC_REFERENCE.md  
Шаблоны кода: см. ANDROID_IMPLEMENTATION_TEMPLATE.md

Начни с создания структуры проекта и Domain слоя.
```

## ✅ Что получится

AI агент создаст:
- ✅ Структуру Android проекта
- ✅ Domain слой (LanguageDetector, VoiceManager, TextProcessor)
- ✅ Data слой (Retrofit API, Repository, Room)
- ✅ UI слой (Compose экраны)
- ✅ Интеграцию всех компонентов

## 🎯 Результат

Полнофункциональное Android приложение на Kotlin, которое:
- Использует логику из Python проекта
- Имеет нативный Android UI
- Работает с Yandex SpeechKit API
- Сохраняет историю в Room Database

---

**Готово!** Теперь можешь использовать эти файлы с любым AI агентом (Claude, ChatGPT, Gemini и т.д.)

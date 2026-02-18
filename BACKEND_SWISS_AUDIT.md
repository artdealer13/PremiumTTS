# Backend Swiss-Quality Audit Report

## Проведённый анализ 15 модулей app/*.py

### ✅ Отлично реализовано (Swiss-качество уже есть):

1. **exceptions.py** ⭐⭐⭐⭐⭐
   - Типизированная иерархия исключений
   - Понятные user_message для каждой ошибки
   - HTTP статусы привязаны к исключениям
   - **Без замечаний**

2. **constants.py** ⭐⭐⭐⭐⭐
   - Single Source of Truth для всех лимитов
   - Хорошая документация (комментарии)
   - Логичная группировка
   - **Без замечаний**

3. **settings.py** ⭐⭐⭐⭐⭐
   - Pydantic для валидации
   - Environment variables централизованы
   - **Без замечаний** (уже Swiss после предыдущего рефакторинга)

4. **database.py** ⭐⭐⭐⭐⭐
   - INSERT OR IGNORE для идемпотентности
   - TypedDict для возвращаемых данных
   - COALESCE в SQL
   - try/except с логированием
   - **Без замечаний** (только что отполировали)

5. **circuit_breaker.py** ⭐⭐⭐⭐
   - Чистая реализация паттерна
   - Dataclass для состояния
   - Типизация
   - Минималистично и надёжно

6. **voice_manager.py** ⭐⭐⭐⭐
   - Простой и понятный
   - Fallback на default voices
   - Без лишней сложности

7. **text_sanitizer.py** ⭐⭐⭐⭐⭐
   - Отличная валидация и санитизация
   - Защита от XSS, binary data, control chars
   - Понятные ValidationError
   - **Без замечаний**

---

## ⚠️ Найденные Swiss-проблемы (требуют полировки):

### Проблема 1: Широкие `except Exception` catches

**Локации:**
- `app/synthesis.py:462` — `except Exception as e:` без спецификации типа
- `app/tts_service.py:344, 474, 532` — `except Exception as e:` в нескольких местах
- `app/audio_processor.py:59` — `except Exception as e:` (есть logger.warning, но слишком широкий)

**Проблема:**
```python
try:
    segment = self.process_chunk(audio_content, 0, format)
    return len(segment)
except Exception as e:  # ⚠️ Ловит ВСЁ, даже KeyboardInterrupt-based
    logger.warning(f"Could not determine audio duration: {e}")
    return 0
```

**Swiss-решение:**
```python
try:
    segment = self.process_chunk(audio_content, 0, format)
    return len(segment)
except (CouldntDecodeError, OSError, ValueError, RuntimeError) as e:
    logger.warning(f"Could not determine audio duration: {e}", exc_info=True)
    return 0
```

**Почему важно:**
- `except Exception` ловит даже `KeyboardInterrupt`-based исключения (в некоторых версиях Python)
- Маскирует неожиданные баги
- Затрудняет debugging (не видно реальный тип ошибки)

---

### Проблема 2: Silent exception swallowing

**Локация:** `app/audio_processor.py:52`

**Проблема:**
```python
finally:
    try:
        os.unlink(temp_path)
    except OSError:
        pass  # ⚠️ Глотает ошибку без логирования
```

**Swiss-решение:**
```python
finally:
    try:
        os.unlink(temp_path)
    except OSError as e:
        logger.debug(f"Could not delete temp file {temp_path}: {e}")
```

**Почему важно:**
- Temp файлы могут накапливаться, если удаление систематически падает
- Нет visibility проблем с filesystem permissions
- Debug mode должен показывать даже мелкие проблемы

---

### Проблема 3: Отсутствие типизации возвращаемых значений

**Локации:**
- `app/language_detector.py` — некоторые методы без `-> Type`
- `app/text_processor.py` — метод `_split_by_words` без return type hint
- `app/synthesis.py` — private методы без полной типизации

**Проблема:**
```python
def _split_by_sentences(text: str, max_length: int):  # ⚠️ Нет -> List[str]
    ...
    return chunks
```

**Swiss-решение:**
```python
def _split_by_sentences(text: str, max_length: int) -> List[str]:
    """Split text by sentences."""
    ...
    return chunks
```

**Почему важно:**
- Type checkers (mypy, pyright) не могут валидировать использование
- IDE не может правильно подсказывать методы
- Саморedocumentация кода

---

### Проблема 4: Magic numbers в коде

**Локация:** `app/audio_processor.py:79`

**Проблема:**
```python
pause_duration = 100 if total_segments > 10 else 50  # ⚠️ Magic numbers
```

**Проблема:** `app/synthesis.py` — несколько мест с hardcoded values

**Swiss-решение:**
Добавить в `constants.py`:
```python
# Audio processing
AUDIO_PAUSE_LONG_MS = 100   # Pause between segments (many segments)
AUDIO_PAUSE_SHORT_MS = 50   # Pause between segments (few segments)
AUDIO_PAUSE_THRESHOLD = 10  # Segments count threshold
```

Использовать:
```python
from .constants import AUDIO_PAUSE_LONG_MS, AUDIO_PAUSE_SHORT_MS, AUDIO_PAUSE_THRESHOLD

pause_duration = AUDIO_PAUSE_LONG_MS if total_segments > AUDIO_PAUSE_THRESHOLD else AUDIO_PAUSE_SHORT_MS
```

---

### Проблема 5: Отсутствует context manager для YandexClient

**Локация:** `app/yandex_client.py`

**Проблема:**
```python
client = YandexClient(...)
# ... использование
await client.close()  # ⚠️ Можно забыть вызвать
```

**Swiss-решение:**
```python
class YandexClient:
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

# Использование:
async with YandexClient(...) as client:
    result = await client.synthesize(...)
# close() вызовется автоматически
```

**Почему важно:**
- Гарантирует cleanup даже при исключениях
- Следует Python best practices
- Предотвращает resource leaks

---

### Проблема 6: Semaphore создаётся лениво без thread-safety

**Локация:** `app/audio_processor.py:66-68`

**Проблема:**
```python
async def get_chunk_duration_ms_async(self, audio_content: bytes, format: str) -> int:
    loop = asyncio.get_running_loop()
    if self._duration_sem is None:  # ⚠️ Race condition при параллельных вызовах
        self._duration_sem = asyncio.Semaphore(4)
    async with self._duration_sem:
        ...
```

**Swiss-решение:**
```python
def __init__(self):
    self._duration_sem = None
    self._sem_lock = asyncio.Lock()

async def get_chunk_duration_ms_async(self, audio_content: bytes, format: str) -> int:
    if self._duration_sem is None:
        async with self._sem_lock:
            if self._duration_sem is None:  # Double-check locking
                self._duration_sem = asyncio.Semaphore(4)
    
    async with self._duration_sem:
        ...
```

**Или проще:**
```python
def __init__(self):
    self._duration_sem = asyncio.Semaphore(4)  # Создать сразу
```

**Почему важно:**
- Race condition: два параллельных вызова могут создать 2 Semaphore
- Semaphore создание дешёвое — нет смысла в lazy init
- Простое решение: создавать в `__init__`

---

### Проблема 7: Неоптимальная работа с памятью в combine_chunks

**Локация:** `app/audio_processor.py:75-119`

**Проблема:**
```python
# Загружаем ВСЕ chunks в память как AudioSegment объекты
audio_segments = await asyncio.gather(*tasks, return_exceptions=True)

# Потом объединяем через +=
for segment in segments:
    combined += segment  # ⚠️ Копирование на каждой итерации
```

**Почему проблема:**
- Для больших файлов (10+ сегментов по 5MB) → 50MB+ в памяти
- `combined += segment` создаёт новый объект каждый раз (квадратичная сложность)

**Swiss-решение:**
Для pydub уже оптимально, но можно:
1. Документировать memory requirements
2. Добавить лимит на количество одновременно обрабатываемых сегментов
3. Использовать `sum()` вместо `+=`:

```python
# Быстрее для pydub:
combined = sum(valid_segments[1:], valid_segments[0])
```

---

## 📊 Итоговая оценка модулей:

| Модуль | Оценка | Критичные проблемы | Рекомендации |
|--------|--------|-------------------|--------------|
| exceptions.py | ⭐⭐⭐⭐⭐ | 0 | - |
| constants.py | ⭐⭐⭐⭐⭐ | 0 | Добавить audio constants |
| settings.py | ⭐⭐⭐⭐⭐ | 0 | - |
| database.py | ⭐⭐⭐⭐⭐ | 0 | - |
| text_sanitizer.py | ⭐⭐⭐⭐⭐ | 0 | - |
| circuit_breaker.py | ⭐⭐⭐⭐ | 0 | Опционально: метрики |
| voice_manager.py | ⭐⭐⭐⭐ | 0 | - |
| **yandex_client.py** | ⭐⭐⭐⭐ | 0 | context manager |
| **audio_processor.py** | ⭐⭐⭐ | 2 | exception handling, semaphore |
| **synthesis.py** | ⭐⭐⭐ | 1 | narrow exception catches |
| **tts_service.py** | ⭐⭐⭐ | 3 | narrow exception catches |
| language_detector.py | ⭐⭐⭐⭐ | 0 | type hints |
| text_processor.py | ⭐⭐⭐⭐ | 0 | type hints |
| utils.py | ⭐⭐⭐ | 1 | silent pass |
| config.py | ⭐⭐⭐⭐ | 0 | - |

---

## 🎯 Приоритеты исправления (Swiss-порядок):

### Priority 1 (Критично):
1. ✅ **Narrow exception catches** в audio_processor.py, synthesis.py, tts_service.py
2. ✅ **Fix silent pass** в audio_processor.py:52 и utils.py:172
3. ✅ **Semaphore race condition** в audio_processor.py

### Priority 2 (Важно):
4. ✅ **Add context manager** для YandexClient
5. ✅ **Extract magic numbers** в constants.py
6. ✅ **Add missing type hints** в private методах

### Priority 3 (Рекомендуется):
7. ⚪ Optimize AudioSegment concatenation (документация)
8. ⚪ Add metrics to CircuitBreaker
9. ⚪ Full docstrings coverage

---

## 🔨 План действий:

```bash
# 1. Исправить критичные проблемы (Priority 1)
# - audio_processor.py: narrow catches + semaphore fix
# - synthesis.py: narrow catches
# - tts_service.py: narrow catches
# - utils.py: log instead of pass

# 2. Добавить в constants.py audio config

# 3. YandexClient context manager

# 4. Type hints для всех методов

# 5. Запустить тесты
pytest -xvs tests/

# 6. mypy type checking (опционально)
mypy app/ --ignore-missing-imports
```

---

**Вывод:**
Backend в целом хорошо спроектирован (exceptions, constants, settings Swiss-качества).  
Основные проблемы: **широкие exception catches** и **недостаточное логирование**.  
После исправления 6 проблем Priority 1-2 → **полный Swiss-made backend**.

# 🇨🇭 Backend Swiss Made - План Улучшений

## Текущее состояние (аудит кода)

### ✅ Что уже хорошо работает:
- Полностью async архитектура (httpx + asyncio)
- Типизация с type hints
- Разделение ответственности (SynthesisPipeline, YandexClient, etc.)
- Профессиональная детекция языка (langdetect)
- Comprehensive error handling с custom exceptions
- 129/129 тестов проходят

### ⚠️ Что можно улучшить:

#### 1. **Логирование** (Standard logging → Loguru)
**Проблема:** 
```python
logger = logging.getLogger(__name__)  # Стандартный logging
logger.info("Message")
```

**Решение:** Loguru - автоматическая ротация, красивый вывод, контекст
```python
from loguru import logger
logger.info("Message")  # + автоматический цвет, время, контекст
```

**Файлы для обновления:**
- app/yandex_client.py (18 вызовов logger)
- app/synthesis.py (12 вызовов)
- app/tts_service.py (15 вызовов)
- app/config.py (setup логирования)
- app/language_detector.py (8 вызовов)
- app/database.py
- app/voice_manager.py
- app/audio_processor.py

**Преимущества:**
- Автоматическая ротация логов (размер + время)
- Красивый цветной вывод в консоли
- Structured logging (JSON support)
- Async-safe
- Один `from loguru import logger` вместо `logging.getLogger(__name__)`

---

#### 2. **Retry Logic** (Custom retry → Tenacity)
**Проблема:** 
```python
async def synthesize_with_retry(self, ..., max_retries: int = 3):
    """Custom retry logic - 40 lines of code"""
    for attempt in range(max_retries):
        try:
            # ...
        except:
            if attempt < max_retries - 1:
                await asyncio.sleep(backoff)
```

**Решение:** Tenacity - профессиональная библиотека retry
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((httpx.TimeoutException, YandexServerError))
)
async def synthesize(self, ...):
    # Простой код без retry logic - tenacity делает все автоматически!
```

**Файлы для обновления:**
- app/yandex_client.py (synthesize_with_retry → decorators)

**Преимущества:**
- Убираем 40+ строк кастомного retry кода
- Exponential backoff из коробки
- Логирование попыток автоматически
- Условные retry (только timeout, не 401)

---

#### 3. **Кэширование** (Manual caching → Cachetools)
**Проблема:**
```python
# Кэш IAM токенов реализован вручную
self._iam_token = None
self._token_expires = 0

if self._iam_token and now < self._token_expires:
    return self._iam_token
```

**Решение:** Cachetools - TTL cache with LRU
```python
from cachetools import TTLCache, cached

# IAM tokens cache (12 hours TTL)
iam_cache = TTLCache(maxsize=10, ttl=39600)  # 11 hours

@cached(cache=iam_cache)
async def get_iam_token(self):
    # Cachetools делает кэширование автоматически!
```

**Также можно кэшировать:**
- Результаты language detection для популярных фраз
- Voice validation results
- Text sanitization patterns

**Файлы для обновления:**
- app/yandex_client.py (IAM token cache)
- app/language_detector.py (опционально - detection cache)

**Преимущества:**
- Автоматическое TTL управление
- Thread-safe / async-safe
- LRU eviction policy
- Статистика cache hits

---

#### 4. **Конфигурация** (Manual Config → Pydantic Settings)
**Проблема:**
```python
class Config:
    LOG_MAX_BYTES = 10 * 1024 * 1024
    LOG_BACKUP_COUNT = 5
    # Жестко заданные константы, нет валидации
```

**Решение:** Pydantic Settings - валидация + .env integration
```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
    
    # Logging
    log_max_bytes: int = Field(default=10_485_760, description="Max log file size")
    log_backup_count: int = Field(default=5, ge=1, le=10)
    
    # Yandex
    yandex_folder_id: str = Field(default="", description="Yandex Cloud folder ID")
    yandex_api_key: str = Field(default="", description="Yandex API key")
    
    # Performance
    request_timeout: float = Field(default=60.0, gt=0)
    max_concurrent_requests: int = Field(default=10, ge=1, le=100)

settings = AppSettings()  # Автоматически читает .env!
```

**Файлы для обновления:**
- app/config.py (переписать на Pydantic)
- .env.example уже создан!

**Преимущества:**
- Автоматическая валидация типов
- Читает .env файлы автоматически
- Документация через Field descriptions
- Type hints для IDE
- Централизованная конфигурация

---

#### 5. **Error Context** (Better error messages)
**Улучшение:**
```python
# Было:
raise ValidationError("Voice is required.")

# Лучше:
raise ValidationError(
    "Voice is required",
    context={"language": language, "provided_voice": voice}
)
```

Добавим context во все исключения для лучшего debugging.

---

## План внедрения (пошаговый)

### Phase 1: Loguru Integration (20 мин) ✅
1. Настроить loguru в config.py
2. Заменить все `logging.getLogger(__name__)` на `from loguru import logger`
3. Запустить тесты → проверить что все работает

### Phase 2: Tenacity Retry (15 мин)
1. Заменить synthesize_with_retry на @retry decorator
2. Упростить код IAM token requests с retry
3. Запустить тесты

### Phase 3: Cachetools (10 мин)
1. Добавить TTL cache для IAM tokens
2. Опционально: cache для language detection
3. Запустить тесты

### Phase 4: Pydantic Settings (20 мин)
1. Создать app/settings.py с AppSettings
2. Заменить Config на settings
3. Обновить все места где используется Config
4. Запустить тесты

### Phase 5: Polish & Test (10 мин)
1. Добавить error context
2. Финальные тесты
3. Commit изменений

---

## Ожидаемые результаты

### Код станет:
- **Проще:** -100 строк кода (убираем retry logic, caching, logging setup)
- **Надежнее:** Tenacity retry + cachetools = меньше ошибок
- **Понятнее:** Loguru красивые логи + Pydantic валидация
- **Быстрее:** Caching сокращает API calls

### Метрики качества:
- ✅ 129/129 тестов продолжат работать (backward compatible)
- ✅ Логи станут читаемыми (цвет + форматирование)
- ✅ Конфигурация через .env (12-factor app)
- ✅ Automatic retry для transient errors
- ✅ Swiss Made качество! 🇨🇭

---

## Начинаем?
**Команда:** `python manage.py check` - проверим текущее состояние
**Затем:** Phase 1 (Loguru) → запустим улучшения!

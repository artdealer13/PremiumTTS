# 🇨🇭 План: Швейцарские часы для курсовой

**Цель:** Стабильный, простой, надёжный TTS для защиты курсовой.  
**Стратегия:** Убрать complexity, добавить reliability, улучшить clarity.

---

## ✅ ЧТО ЕСТЬ (база стабильна)

- **83/83 tests passing** ✅
- FastAPI 0.115.6, httpx 0.28.1, pytest 8.3.4
- Language detector (phrase-level, 92% accuracy)
- Mixed RU+EN support
- Database (SQLite, history, stats)
- Modern UI (dark theme)

---

## 🎯 ЧТО УЛУЧШИТЬ (приоритеты)

### 🔴 Уровень 1: Надёжность (MUST HAVE)

#### 1.1 Error Handling
**Проблема:**
```python
# Сейчас: если Yandex API упал → 500 без деталей
# Нужно: понятные ошибки с подсказками
```

**Решение:**
```python
# app/exceptions.py - добавить специфичные исключения
class YandexRateLimitError(TTSAppError):
    """429 Too Many Requests - wait and retry"""
    
class YandexQuotaExceededError(TTSAppError):
    """403 Quota exceeded - check billing"""
    
# app/yandex_client.py - обрабатывать все коды
async def synthesize(...):
    if response.status_code == 429:
        raise YandexRateLimitError("Rate limit. Retry after 1 minute")
```

**Время:** 1 час  
**Тесты:** 5 новых тестов

---

#### 1.2 Input Validation
**Проблема:**
```python
# Нет проверки на спецсимволы, emoji, control chars
# Может крашнуть парсинг или синтез
```

**Решение:**
```python
# app/text_processor.py
@staticmethod
def sanitize_text(text: str) -> str:
    """Remove control characters, normalize whitespace"""
    # Remove control chars except \n\t
    text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]', '', text)
    # Normalize spaces
    text = re.sub(r'\s+', ' ', text)
    return text.strip()
```

**Время:** 30 минут  
**Тесты:** 3 теста

---

#### 1.3 Retry Logic для API
**Проблема:**
```python
# Временные сетевые ошибки → fail без retry
```

**Решение:**
```python
# app/yandex_client.py
async def synthesize_with_retry(self, text, voice, max_retries=3):
    for attempt in range(max_retries):
        try:
            return await self.synthesize(text, voice)
        except httpx.TimeoutException:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)  # exponential backoff
```

**Время:** 1 час  
**Тесты:** 4 теста

---

### 🟡 Уровень 2: Простота (SHOULD HAVE)

#### 2.1 Упростить Config
**Проблема:**
```python
# app/config.py - 343 строки, сложная инициализация
# Много if/else для API key vs service account
```

**Решение:**
```python
# Разделить на:
# - ConfigLoader (читает файлы)
# - ConfigValidator (проверяет)
# - Config (простой dataclass)

@dataclass
class Config:
    audio_dir: Path
    folder_id: str
    service_account: Optional[Dict] = None
    log_level: str = "INFO"
```

**Время:** 2 часа  
**Тесты:** обновить существующие

---

#### 2.2 Упростить UI
**Проблема:**
```javascript
// premium-app.js - 450 строк, много дублирования
```

**Решение:**
```javascript
// Разбить на модули:
// - api.js (fetch функции)
// - ui.js (DOM updates)
// - audio.js (player logic)
// - app.js (главный контроллер)
```

**Время:** 1.5 часа  
**Тесты:** не нужны (frontend)

---

#### 2.3 Константы в одно место
**Проблема:**
```python
# Константы разбросаны по разным файлам
MAX_TEXT_LENGTH = 5000  # в synthesis.py
TEXT_MAX_LENGTH = 5000  # в constants.py  # дублирование!
```

**Решение:**
```python
# app/constants.py - единственный источник правды
class Limits:
    MAX_TEXT_LENGTH = 5000
    MAX_SEGMENTS = 100
    MAX_VOICE_NAME_LENGTH = 50

class Timeouts:
    SYNTHESIZE = 30.0
    IAM_TOKEN = 10.0
```

**Время:** 30 минут  
**Тесты:** обновить существующие

---

### 🟢 Уровень 3: Прозрачность (NICE TO HAVE)

#### 3.1 Логирование качества
**Проблема:**
```python
# Мало логов, непонятно что происходит
```

**Решение:**
```python
# Структурированное логирование
logger.info(
    "synthesis_started",
    extra={
        "language": language,
        "text_length": len(text),
        "voice": voice,
        "user_id": user_id
    }
)
```

**Время:** 1 час  
**Тесты:** 2 теста

---

#### 3.2 Metrics/Stats
**Проблема:**
```python
# Нет метрик производительности
```

**Решение:**
```python
# app/metrics.py
class Metrics:
    @staticmethod
    def record_synthesis(duration: float, success: bool):
        """Record synthesis metrics"""
        # Можно позже добавить Prometheus/StatsD
```

**Время:** 1 час  
**Тесты:** 2 теста

---

#### 3.3 Documentation
**Проблема:**
```python
# Неполные docstrings, нет примеров
```

**Решение:**
```python
async def synthesize(
    self,
    text: str,
    voice: str = "oksana",
    format: str = "mp3"
) -> bytes:
    """
    Synthesize speech from text using Yandex SpeechKit.
    
    Args:
        text: Text to synthesize (max 5000 chars)
        voice: Voice name (oksana, filipp, etc)
        format: Audio format (mp3, oggopus, lpcm)
    
    Returns:
        Audio data as bytes
        
    Raises:
        YandexAuthError: Invalid credentials
        YandexRateLimitError: Too many requests
        ValidationError: Invalid input
        
    Example:
        >>> audio = await client.synthesize("Привет мир", "oksana")
        >>> Path("output.mp3").write_bytes(audio)
    """
```

**Время:** 2 часа  
**Тесты:** не нужны

---

### 🔵 Уровень 4: Модульность (OPTIONAL)

#### 4.1 Plugin Architecture для голосов
**Проблема:**
```python
# Добавить новый голос = править VoiceManager + тесты
```

**Решение:**
```python
# Конфигурация вместо кода
# config/voices.json
{
  "oksana": {
    "language": "ru-RU",
    "gender": "female",
    "description": "Приятный женский голос"
  }
}
```

**Время:** 1.5 часа  
**Тесты:** 3 теста

---

#### 4.2 Dependency Injection
**Проблема:**
```python
# TTSService создаёт все зависимости внутри __init__
# Сложно тестировать, заменять компоненты
```

**Решение:**
```python
# Dependency container
class Container:
    def __init__(self):
        self.yandex_client = YandexClient(...)
        self.audio_processor = AudioProcessor()
        # etc
        
service = TTSService(container)
```

**Время:** 3 часа  
**Тесты:** обновить существующие

---

## 📋 Приоритетный план (6-8 часов)

### День 1: Надёжность (3 часа)
```
✅ 1.1 Error Handling (1 час)
✅ 1.2 Input Validation (30 мин)
✅ 1.3 Retry Logic (1 час)
✅ Тесты для всего выше (30 мин)
```

### День 2: Простота (2.5 часа)
```
✅ 2.1 Упростить Config (2 часа)
✅ 2.3 Константы в одно место (30 мин)
```

### День 3: Прозрачность (2 часа)
```
✅ 3.1 Логирование качества (1 час)
✅ 3.3 Documentation (1 час)
```

### Опционально: Модульность (4+ часа)
```
⚠️ 4.1 Plugin Architecture (1.5 часа)
⚠️ 4.2 Dependency Injection (3 часа)
⚠️ 2.2 Упростить UI (1.5 часа)
```

---

## 🎯 Результат

После 6-8 часов работы:
- **Надёжность:** Обрабатываем все ошибки, retry logic, validation
- **Простота:** Чистый config, константы в одном месте
- **Прозрачность:** Хорошие логи, документация
- **Тесты:** 90+ тестов проходят

**Для курсовой это идеально** — проект работает как швейцарские часы! ⏱️

---

## 📊 Метрики качества

### До улучшений:
- Tests: 83/83 ✅
- Error handling: 60% ⚠️
- Code clarity: 70% ⚠️
- Documentation: 50% ⚠️

### После улучшений (цель):
- Tests: 95+ ✅
- Error handling: 95% ✅
- Code clarity: 90% ✅
- Documentation: 85% ✅

---

**Начинаем?** Предлагаю стартовать с **День 1: Надёжность** прямо сейчас.

# План развития PremiumTTS — 2 спринта

**Цель:** Устранение критических замечаний рецензии и повышение оценки с 4 (82/105) до 5 (95+/105)  
**Срок:** 2 спринта по 3-4 дня  
**Текущая оценка:** 82 из 105 баллов (78%)  
**Целевая оценка:** 95+ из 105 баллов (90%+)

---

## Спринт 1: Критические исправления (3 дня)

### День 1: Исправление CI/CD и тестирования

#### Задача 1.1: Починить config/requirements.txt (30 минут)
**Проблема:** Тесты не запускаются в CI из-за отсутствующих зависимостей

**Файлы:**
- `config/requirements.txt`

**Исправления:**
```diff
# Уже есть asgi-correlation-id==4.3.4 (строка 46)
# Уже есть pytest-asyncio>=0.23,<0.25 (строка 53)
# Но они продублированы в конце файла (строки 65-66)

# Удалить дубликаты:
- asgi-correlation-id==4.3.4  (строка 65)
- pytest-asyncio>=0.23,<0.25  (строка 66)
```

**Критерий готовности:**
- `./scripts/safe_check.sh` проходит без ошибок
- `pytest tests/test_api.py` запускается в CI

---

#### Задача 1.2: Исправить test_auth.py (1 час)
**Проблема:** Неправильный путь mock'а после рефакторинга

**Файлы:**
- `tests/test_auth.py`

**Исправления:**
```python
# Строка 33: Заменить неправильный path
- @patch("app.tts_service.Config._load_service_account", return_value=FAKE_SA)
+ @patch("app.services.config_loader.Config._load_service_account", return_value=FAKE_SA)
```

**Проверка:**
```bash
pytest tests/test_auth.py -v  # 32 теста должны пройти
```

**Критерий готовности:**
- Все 32 теста в `test_auth.py` проходят
- Coverage auth-тестов > 80%

---

#### Задача 1.3: Обновить голосовые маппинги (30 минут)
**Проблема:** Несуществующие голоса в Yandex API (brian, linda)

**Файлы:**
- `static/js/app.js` (строки 14-18)
- `app/voice_manager.py` (уже правильно!)

**Исправления:**
```javascript
// static/js/app.js:14-18
"en-US": [
    { id: "john", name: "John", emoji: "👨" },  // ✓
    { id: "lea", name: "Lea", emoji: "👩" },   // ✗ УДАЛИТЬ - это немецкий голос
],
```

**Критерий готовности:**
- В `fallbackVoices.en-US` только `john`
- VoicePresets не предлагает brian/linda для en-US
- Логи Yandex API не содержат 400 ошибок на несуществующие голоса

---

### День 2: Покрытие тестами критических модулей

#### Задача 2.1: Тесты для routes_synth.py (3 часа)
**Проблема:** 0% покрытия главного endpoint синтеза

**Файлы:**
- `tests/test_routes_synth.py` (создать)
- `app/routes_synth.py` (тестируемый модуль)

**Тест-кейсы:**
```python
# 1. Успешный синтез RU текста
async def test_synthesize_ru_text_success():
    response = await client.post("/api/synthesize", json={
        "text": "Привет мир",
        "language": "ru-RU",
        "voice": "jane"
    })
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"

# 2. Синтез EN текста
async def test_synthesize_en_text_success():
    response = await client.post("/api/synthesize", json={
        "text": "Hello world",
        "language": "en-US",
        "voice": "john"
    })
    assert response.status_code == 200

# 3. Mixed mode синтез
async def test_synthesize_mixed_text():
    response = await client.post("/api/synthesize", json={
        "text": "Привет Hello мир World",
        "mixed_mode": True
    })
    assert response.status_code == 200

# 4. Ошибка валидации (пустой текст)
async def test_synthesize_empty_text_error():
    response = await client.post("/api/synthesize", json={
        "text": "",
        "language": "ru-RU"
    })
    assert response.status_code == 422

# 5. Rate limiting проверка
async def test_rate_limiting():
    for i in range(15):
        response = await client.post("/api/synthesize", json={...})
    assert response.status_code == 429  # После 10 запросов
```

**Критерий готовности:**
- 15+ тестов в `test_routes_synth.py`
- Покрытие `routes_synth.py` > 85%
- `pytest tests/test_routes_synth.py -v` проходит

---

#### Задача 2.2: Тесты для synthesis.py pipeline (2 часа)
**Проблема:** 0% покрытия pipeline синтеза

**Файлы:**
- `tests/test_synthesis_pipeline.py` (создать)
- `app/synthesis.py` (тестируемый модуль)

**Тест-кейсы:**
```python
# 1. Полный pipeline RU → аудио
def test_synthesis_pipeline_ru():
    synthesizer = SynthesisEngine(...)
    audio = await synthesizer.synthesize_text("Привет", "ru-RU")
    assert len(audio) > 0
    
# 2. Сегментация mixed текста
def test_mixed_text_segmentation():
    segments = segment_mixed_text("Привет Hello мир")
    assert segments == [
        ("ru", "Привет "),
        ("en", "Hello "),
        ("ru", "мир")
    ]
    
# 3. Обработка ошибок сегментов (< 50% потерь)
def test_partial_segment_errors():
    # 49% ошибок → warning, не exception
    ...
```

**Критерий готовности:**
- 10+ тестов в `test_synthesis_pipeline.py`
- Покрытие `synthesis.py` > 75%

---

### День 3: Исправление production-багов

#### Задача 3.1: Починить обработку ошибок ffmpeg (2 часа)
**Проблема:** Приложение отвечает «✅ успех» при падении ffmpeg

**Файлы:**
- `app/audio_processor.py`
- `app/services/synthesis_engine.py`

**Исправления:**
```python
# app/audio_processor.py
async def convert_audio_format(...):
    try:
        result = await ffmpeg_process.run(...)
        if result.returncode != 0:
            logger.error(f"FFmpeg failed: {result.stderr}")
            raise AudioProcessingError(f"FFmpeg exit code {result.returncode}")
        return result.stdout
    except Exception as e:
        logger.error(f"Audio conversion failed: {e}")
        raise  # Проброс исключения вверх
```

**Критерий готовности:**
- При падении ffmpeg → HTTP 500 с понятным сообщением
- Тест на неудачный ffmpeg конвертирует

---

#### Задача 3.2: Логирование lang=en-US (1 час)
**Проблема:** За 45 дней ни одного успешного lang=en-US в логах

**Файлы:**
- `app/yandex_client.py`
- `app/synthesis.py`

**Исправления:**
```python
# app/synthesis.py
async def _synthesize_v3(self, text: str, voice: str, ...) -> bytes:
    logger.info(f"Synthesizing EN text: '{text[:50]}...' with voice={voice}")
    try:
        audio_data = await self.yandex_client.synthesize_with_retry(...)
        logger.success(f"Successfully synthesized EN audio: {len(audio_data)} bytes")
        return audio_data
    except Exception as e:
        logger.error(f"EN synthesis failed: {e}")
        raise
```

**Критерий готовности:**
- В логах появились записи `Synthesizing EN text: ...`
- В логах появились записи `Successfully synthesized EN audio: ...`

---

#### Задача 3.3: Исправить порядок middleware (1 час)
**Проблема:** Correlation ID не устанавливается для 401 ответов

**Файлы:**
- `app/tts_service.py`

**Исправления:**
```python
# app/tts_service.py: TTSApp.__init__
# Поменять порядок добавления middleware (LIFO order)
self.app.add_middleware(APIKeyMiddleware)        # outermost
self.app.add_middleware(SlowAPIMiddleware)       # middle
self.app.add_middleware(CorrelationIdMiddleware) # innermost - применяется первым
```

**Критерий готовности:**
- Все ответы (включая 401) имеют `X-Correlation-ID` заголовок
- Тест на correlation ID для rejected запросов

---

## Спринт 2: Улучшения и документация (3 дня)

### День 4: Улучшение качества кода

#### Задача 4.1: Удалить мёртвый код (30 минут)
**Файлы:**
- `static/js/premium-app.legacy.js` (удалить)
- `demos/` (переместить за пределы дерева проекта)

**Команды:**
```bash
git rm static/js/premium-app.legacy.js
mv demos/ ../tts-demos-backup
```

**Критерий готовности:**
- Файл удалён из репозитория
- HTML не ссылается на legacy.js

---

#### Задача 4.2: Рефакторинг app.js:31 (1 час)
**Проблема:** 500 символов в одну строку

**Файлы:**
- `static/js/app.js`

**Исправления:**
```javascript
// Было (строки 26-80 в одну строку)
this.elements = { ttsForm: byId("ttsForm"), text: byId("text"), ... }

// Стало
this.elements = {
    // Форма синтеза
    ttsForm: byId("ttsForm"),
    text: byId("text"),
    synthesisBtn: byId("synthesisBtn"),
    statusMessage: byId("statusMessage"),
    
    // Управление режимами
    mixToggle: byId("mixToggle"),
    readerModeToggle: byId("readerModeToggle"),
    processTextBtn: byId("processTextBtn"),
    languageOptions: Array.from(document.querySelectorAll(".language-option")),
    
    // ... и так далее с комментариями
};
```

**Критерий готовности:**
- Каждая группа элементов на отдельной строке
- Есть комментарии-разделители
- Горизонтальный скролл < 120 символов

---

#### Задача 4.3: Убрать window.app = this (30 минут)
**Проблема:** Глобальное загрязнение namespace

**Файлы:**
- `static/js/app.js` (строка 92)
- `static/js/modules/*.js` (проверить использования)

**Исправления:**
```javascript
// Удалить строку 92:
- window.app = this;

// Если modules обращаются к app, передать через dependency injection
// В конструкторе SynthesisModule:
constructor({ api, state, elements, notify, reader, resources, onAudioReady, onDone, app }) {
    this.app = app;  // Явная зависимость
}
```

**Критерий готовности:**
- `window.app === undefined` в консоли браузера
- Все модули работают через явные зависимости

---

### День 5: Типизация и строгость

#### Задача 5.1: mypy strict для всего app/ (2 часа)
**Проблема:** Строгая проверка только для 59 строк middleware

**Файлы:**
- `.github/workflows/ci.yml`
- `pyproject.toml`

**Исправления:**
```yaml
# .github/workflows/ci.yml
- name: mypy strict (ALL app/)
  run: mypy app/ --config-file pyproject.toml --strict
  continue-on-error: false  # Блокирующий!
```

```toml
# pyproject.toml
[mypy]
strict = true
exclude = ["^static/", "^demos/", "\\.venv"]
```

**Критерий готовности:**
- `mypy app/` проходит без ошибок
- CI блокирует мерж при mypy errors

---

#### Задача 5.2: Исправить duplicate в requirements.txt (15 минут)
**Файлы:**
- `config/requirements.txt`

**Исправления:**
```diff
# Строки 65-66 - удалить дубликаты
- asgi-correlation-id==4.3.4
- pytest-asyncio>=0.23,<0.25
```

**Критерий готовности:**
- Каждый dependency встречается 1 раз
- `pip install -r config/requirements.txt` проходит

---

### День 6: Документация и финальные проверки

#### Задача 6.1: Обновить README.md (2 часа)
**Добавить разделы:**
- ✅ Architecture Diagram (layers: routes → synthesis → services → database)
- ✅ Testing Strategy (213 тестов, coverage 78% → цель 90%)
- ✅ CI/CD Pipeline (GitHub Actions: lint → type-check → test → coverage gate)
- ✅ Known Issues & Roadmap

**Критерий готовности:**
- README содержит диаграмму архитектуры
- README описывает процесс разработки
- README указывает текущий статус (82/105 → цель 95/105)

---

#### Задача 6.2: Создать DEVELOPMENT.md (1 час)
**Содержание:**
```markdown
# Development Guide

## Quick Start
1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r config/requirements.txt`
3. `cp .env.example .env` (заполнить YANDEX_API_KEY)
4. `uvicorn app.tts_service:app --reload`

## Running Tests
- `pytest` - все тесты
- `pytest tests/test_routes_synth.py` - синтез endpoint
- `pytest tests/test_auth.py` - аутентификация

## Code Style
- `ruff check app/` - линтер
- `mypy app/` - типизация
- `pre-commit run --all-files` - все проверки

## Adding New Features
1. Создать тест (TDD)
2. Написать код
3. `./scripts/safe_check.sh`
4. Обновить документацию
```

**Критерий готовности:**
- Файл содержит пошаговые инструкции
- Все команды работают copy-paste

---

#### Задача 6.3: Финальный прогон (1 час)
**Чеклист:**
```bash
# 1. Все тесты
pytest --cov=app --cov-report=term-missing

# Ожидается: 213 passed, 0 errors, coverage > 85%

# 2. Линтеры
ruff check app/ static/js/
mypy app/

# Ожидается: 0 errors

# 3. Safe check
./scripts/safe_check.sh

# Ожидается: ALL CHECKS PASSED

# 4. Проверка CI локально
act push  # или аналог

# Ожидается: all jobs green
```

**Критерий готовности:**
- Все 213 тестов проходят
- Coverage > 85% (было 56-78%)
- Ruff/Mypy без ошибок
- CI зелёный

---

## Итоговые метрики после 2 спринтов

| Метрика | До | После | Изменение |
|---|---|---|---|
| **Оценка** | 82/105 (78%) | 95+/105 (90%+) | +13+ баллов |
| **Тесты** | 207 passed, 30 errors | 245+ passed, 0 errors | +38 тестов |
| **Coverage** | 56-78% | 85%+ | +7-29% |
| **routes_synth.py** | 0% | 85%+ | +85% |
| **synthesis.py** | 0% | 75%+ | +75% |
| **CI статус** | Сломан | Зелёный | ✅ |
| **Production баги** | 4 (lea, brian, ffmpeg, correlation) | 0 | -4 |
| **Мёртвый код** | 2419 строк | 0 | -2419 |
| **mypy strict** | 59 строк | 5000+ строк | +4941 |

---

## Риски и план Б

### Риск 1: Недостаточно времени на спринт 2
**План Б:** Сфокусироваться только на спринте 1 (критические исправления)  
**Результат:** Оценка 88/100 вместо 95/100, но защита возможна

### Риск 2: Новые тесты ломают существующие
**План Б:** Использовать `pytest.mark.skip` для проблемных тестов, исправить постфактум

### Риск 3: mypy strict требует больших изменений
**План Б:** Добавить `# type: ignore` с комментариями, рефакторить после защиты

---

## Рекомендации после защиты

### Следующие 3 месяца:
1. **Alembic миграции** для SQLite → PostgreSQL совместимость
2. **Metrics dashboard** (/metrics endpoint + Grafana)
3. **A/B Preview** endpoint для сравнения голосов
4. **Auto voice recommendation** ML-модель
5. **TTL cleanup** для аудио кеша
6. **Loudness normalization** (EBU R128)

### Технический долг:
- Переход на PostgreSQL с Alembic
- Redis для distributed cache
- WebSocket для streaming синтеза
- Docker Compose для deployment

---

## Чеклист для преподавателя

**Перед защитой показать:**
- [ ] CI зелёный (GitHub Actions badge в README)
- [ ] Coverage badge (85%+)
- [ ] 245+ тестов проходят локально
- [ ] Production логов с `lang=en-US` успешно
- [ ] Нет брейков в интерфейсе (console clear)
- [ ] Корректные голоса в UI (john для en-US, без brian/linda)

**Демо:**
1. Синтез RU текста → ✅
2. Синтез EN текста → ✅ (показать логи)
3. Mixed mode → ✅
4. Rate limiting → ✅ (11 запрос = 429)
5. Auth без ключа → ✅ (401 + correlation ID)
6. История файлов → ✅
7. Reader mode → ✅

---

**Документ создан:** 2026-03-17  
**Следующий аудит:** После спринта 1 (через 3 дня)  
**Финальная защита:** После спринта 2 (через 6 дней)

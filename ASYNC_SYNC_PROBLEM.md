# Проблема смешения async/sync

## 🔴 КРИТИЧЕСКАЯ ПРОБЛЕМА

### Текущая реализация блокирует event loop

#### Проблема 1: `get_iam_token()` - async функция с sync вызовом

```python
# app/yandex_client.py
async def get_iam_token(self) -> str:  # async функция
    # ...
    response = self.session.post(...)  # ❌ СИНХРОННЫЙ requests.post
```

**Что происходит**:
- FastAPI вызывает `await get_iam_token()`
- Внутри выполняется синхронный `requests.post()`
- Это блокирует весь event loop
- Другие запросы ждут

**Влияние**:
- 🔴 Производительность падает
- 🔴 Приложение не может обрабатывать параллельные запросы
- 🔴 Пользователи ждут дольше

#### Проблема 2: `synthesize()` - sync функция в async контексте

```python
# app/yandex_client.py
def synthesize(...) -> bytes:  # синхронная функция
    response = self.session.post(...)  # синхронный вызов
```

**Использование**:
```python
# app/tts_service.py
task = loop.run_in_executor(None, self.yandex_client.synthesize, ...)
```

**Что происходит**:
- Каждый вызов создает новый поток
- Overhead на создание/уничтожение потоков
- Не оптимально, но работает

## ✅ РЕШЕНИЕ: Переписать на httpx

### Почему httpx:
- ✅ Нативный async HTTP клиент
- ✅ API похож на requests (легко мигрировать)
- ✅ Не блокирует event loop
- ✅ Поддерживает retry (как requests)

### План миграции:

1. **Добавить httpx в requirements.txt**
2. **Переписать yandex_client.py на httpx**
3. **Обновить тесты**
4. **Проверить что все работает**

### Пример миграции:

**Было (requests)**:
```python
response = self.session.post(url, json=data, timeout=10)
response.raise_for_status()
return response.json()["iamToken"]
```

**Станет (httpx)**:
```python
async with httpx.AsyncClient() as client:
    response = await client.post(url, json=data, timeout=10)
    response.raise_for_status()
    return response.json()["iamToken"]
```

## ⚠️ РИСКИ МИГРАЦИИ

### Низкий риск:
- httpx API похож на requests
- Легко мигрировать
- Есть тесты для проверки

### Средний риск:
- Нужно переписать весь yandex_client.py
- Требует тестирования
- Может быть баги при миграции

## 📊 ВЛИЯНИЕ НА ПРОЕКТ

### Если НЕ исправить:
- ⚠️ Производительность страдает
- ⚠️ Не может обрабатывать много запросов одновременно
- ⚠️ Пользователи ждут дольше

### Если исправить:
- ✅ Производительность улучшится
- ✅ Может обрабатывать много запросов
- ✅ Пользователи получают ответ быстрее

## 🎯 РЕКОМЕНДАЦИЯ

**Исправить обязательно**, но:
1. Сначала исправить тест
2. Потом мигрировать на httpx
3. Тщательно протестировать
4. Обновить документацию

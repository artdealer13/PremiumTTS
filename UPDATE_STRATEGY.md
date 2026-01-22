# Стратегия безопасного обновления

## 🎯 Цель: Обновить зависимости без поломок

## 📋 План обновления (по приоритету)

### Приоритет 1: Критические уязвимости (обновить немедленно)
- cryptography - если есть CVE
- PyJWT - если есть CVE
- requests - если есть CVE

### Приоритет 2: Важные обновления (обновить с тестами)
- fastapi: 0.104.1 → 0.115.0 (проверить breaking changes)
- uvicorn: 0.24.0 → 0.30.0 (проверить breaking changes)

### Приоритет 3: Мелкие обновления (обновить когда удобно)
- pydub, audioop-lts, jinja2, aiofiles

## 🔧 Процесс обновления

### Шаг 1: Подготовка
```bash
# Создать ветку для обновления
git checkout -b update-dependencies

# Создать backup requirements
cp config/requirements.txt config/requirements.txt.backup
```

### Шаг 2: Обновить одну библиотеку
```bash
# Например, requests
pip install --upgrade requests

# Обновить requirements.txt
pip freeze | grep requests >> config/requirements.txt.new
```

### Шаг 3: Запустить тесты
```bash
python3 -m pytest tests/ -v
```

### Шаг 4: Проверить приложение
```bash
python3 run_app.py
# Проверить что все работает
```

### Шаг 5: Если все OK - коммит
```bash
git add config/requirements.txt
git commit -m "Update requests to X.X.X"
```

## ⚠️ ОСТОРОЖНО: Breaking Changes

### FastAPI 0.104 → 0.115
- Возможны изменения в API
- Проверить все endpoints
- Проверить middleware

### Uvicorn 0.24 → 0.30
- Возможны изменения в конфигурации
- Проверить запуск
- Проверить логирование

## 📊 Чеклист перед обновлением

- [ ] Создать backup requirements.txt
- [ ] Создать git ветку
- [ ] Запустить все тесты (должны пройти)
- [ ] Проверить pip-audit на уязвимости
- [ ] Прочитать changelog библиотеки
- [ ] Обновить одну библиотеку
- [ ] Запустить тесты снова
- [ ] Проверить приложение вручную
- [ ] Если OK - коммит
- [ ] Если НЕ OK - откатить

## 🚨 Откат изменений

Если что-то сломалось:
```bash
# Откатить изменения
git checkout config/requirements.txt

# Переустановить старые версии
pip install -r config/requirements.txt
```

## ✅ Итоговый чеклист

После всех обновлений:
- [ ] Все тесты проходят
- [ ] Приложение запускается
- [ ] Нет ошибок в логах
- [ ] pip-audit не показывает критических уязвимостей
- [ ] Версии зафиксированы в requirements.txt.locked

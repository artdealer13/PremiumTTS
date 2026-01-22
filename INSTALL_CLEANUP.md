# Инструкция по очистке зависимостей

## ⚠️ ВАЖНО: Выполнить после изменений в requirements.txt

### Шаг 1: Удалить старые зависимости

```bash
cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS
source venv/bin/activate

# Удалить дубликаты
pip uninstall -y python-jose python-dotenv watchfiles
```

### Шаг 2: Переустановить зависимости

```bash
pip install -r config/requirements.txt
```

### Шаг 3: Проверить что все работает

```bash
# Запустить тесты
python3 -m pytest tests/test_dependencies.py -v

# Проверить импорты
python3 -c "from app.tts_service import service; print('✅ OK')"
```

### Шаг 4: Проверить что приложение запускается

```bash
python3 run_app.py
# Должно запуститься без ошибок
```

## 📊 Ожидаемый результат:

- ✅ python-jose удален (не используется)
- ✅ python-dotenv остается как транзитивная зависимость uvicorn
- ✅ watchfiles остается как транзитивная зависимость uvicorn
- ✅ Все тесты проходят
- ✅ Приложение запускается

## 🔍 Проверка:

После выполнения команд проверьте:
```bash
# Проверить что python-jose удален
pip list | grep jose
# Должно быть пусто

# Проверить что PyJWT установлен
pip list | grep -i jwt
# Должно показать: PyJWT

# Проверить количество зависимостей
pip list | wc -l
# Должно быть меньше чем было
```

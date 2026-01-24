# Запуск приложения и тестов

## Быстрый старт

**Рекомендуется:** всегда запускать через скрипты — они сами подхватывают `.venv` / `venv` и ставят зависимости.

```bash
cd /path/to/PremiumTTS
chmod +x start_premium.sh run_and_test.sh   # один раз
./start_premium.sh
```

Либо тесты + приложение:

```bash
./run_and_test.sh
```

Скрипты ищут venv в порядке: `.venv` → `venv` → `../venv`.  
Приложение: http://127.0.0.1:8084. Остановка: **Ctrl+C**.

---

## По отдельности

### Только тесты

```bash
source .venv/bin/activate   # или venv / ../venv
python -m pytest tests/ -v --tb=short
```

### Только приложение

```bash
./start_premium.sh
```

Либо вручную (обязательно активировать venv):

```bash
source .venv/bin/activate
pip install -r config/requirements.txt
python run_app.py
```

---

## Если зависает (Cursor-терминал)

Терминал в Cursor часто зависает на `pytest` и долгих командах.

1. **Запускайте в системном терминале** (Terminal.app, iTerm):  
   `cd .../PremiumTTS` → `./start_premium.sh` или `./run_and_test.sh`.
2. **Быстрый дымовой тест** (2–3 сек):
   ```bash
   chmod +x smoke_test.sh
   ./smoke_test.sh
   ```
   Гоняет только `test_dependencies` + `test_timeouts`. Если OK — окружение в порядке.
3. **Не вставляйте вывод скриптов** в терминал — shell выполнит его как команды.

---

## Виртуальное окружение

Поддерживаются: `.venv`, `venv`, `../venv`. `start_premium.sh` создаёт `.venv`, если ничего нет.  
Не копируйте вывод скриптов в терминал — это выполняет строки как команды.

---

## Что поправлено

- **test_dependencies**: проверка `httpx` вместо `requests`.
- **test_timeouts**: тесты переведены на `httpx` (таймауты, `TimeoutException`).
- **run_and_test.sh**: один скрипт «тесты → запуск приложения».
- **audio_processor**: `get_running_loop()` вместо устаревшего `get_event_loop()`.
- **tts_service**: правильный `media_type` для lpcm/wav (`audio/wav`).
- **config**: понятная ошибка при отсутствии ключа; обработка неверного JSON.
- **WEAK_POINTS.md**: уточнено про отсутствие retry при httpx.

О готовности проекта и миксе RU/EN с акцентами: **PROJECT_STATUS.md**.

**Коммитить часто** (в Terminal.app): `./git_save.sh` — см. **NEXT_PRIORITIES.md**.

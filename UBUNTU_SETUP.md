# Запуск MAgNOlia TTS на Ubuntu Linux

Пошаговая инструкция без геморроя.

> **Для курсовой:** см. **КУРСОВАЯ.md** — полная документация.

---

## 1. Системные зависимости

```bash
# Python 3.10+ и venv
sudo apt update
sudo apt install -y python3 python3-venv python3-pip

# FFmpeg — обязательно для pydub (склейка аудио)
sudo apt install -y ffmpeg

# Проверка
python3 --version   # должно быть 3.10+
ffmpeg -version     # без ошибок
```

---

## 2. Клонирование / копирование проекта

```bash
# Если через git
git clone <url-репозитория> PremiumTTS
cd PremiumTTS

# Или скопируйте папку PremiumTTS на ноутбук
cd ~/PremiumTTS   # или ваш путь
```

---

## 3. Ключ Yandex (опционально)

**Без ключа приложение запустится** — откроется интерфейс, синтез покажет понятную ошибку.

Чтобы включить синтез:
1. Открой **YANDEX_KEY_PROMPT.md**
2. Скопируй промпт в Yandex GPT или ChatGPT
3. Выполни шаги из ответа
4. Положи `service_account_key.json` в папку проекта

```bash
cp /path/to/service_account_key.json ~/PremiumTTS/
```

При 401 при синтезе — см. **YANDEX_SETUP.md**.

---

## 4. Запуск

```bash
cd ~/PremiumTTS

# Права на скрипт (один раз)
chmod +x start_premium.sh

# Запуск
./start_premium.sh
```

Скрипт сам создаст venv (если нет), установит зависимости и запустит приложение.

**Откройте в браузере:** http://127.0.0.1:8084

Остановка: **Ctrl+C**.

---

## 5. Ручной запуск (если скрипт не работает)

```bash
cd ~/PremiumTTS

# Создать venv
python3 -m venv .venv
source .venv/bin/activate

# Установить зависимости
pip install -r config/requirements.txt

# Запустить
python run_app.py
```

Браузер: http://127.0.0.1:8084

---

## 6. Частые проблемы

### «ffmpeg: command not found»
```bash
sudo apt install ffmpeg
```

### «service_account_key.json не найден»
Положите ключ в `~/PremiumTTS/service_account_key.json`.

### «Address already in use» (порт 8084 занят)
```bash
# Убить процесс на порту 8084
sudo lsof -ti:8084 | xargs kill -9
# или
sudo fuser -k 8084/tcp
```

### «Permission denied» при запуске скрипта
```bash
chmod +x start_premium.sh
```

### Python 3.13 и audioop
Если ошибка про `audioop` — в requirements уже есть `audioop-lts` для Python 3.13. Если не ставится:
```bash
pip install audioop-lts
```

### Доступ с другого устройства в сети
По умолчанию приложение слушает `0.0.0.0:8084`, значит доступно по IP ноутбука. Узнать IP:
```bash
hostname -I | awk '{print $1}'
```
Откройте в браузере на телефоне/ПК: `http://<IP>:8084`

---

## 7. Краткая шпаргалка

```bash
cd ~/PremiumTTS
chmod +x start_premium.sh
./start_premium.sh
# → http://127.0.0.1:8084
# Ctrl+C — остановить
```

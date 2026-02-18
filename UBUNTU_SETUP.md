# Ubuntu Setup (PremiumTTS)

Короткая инструкция для запуска проекта на Ubuntu 22.04+.

## 1) Быстрый старт (рекомендуется)

```bash
cd PremiumTTS
chmod +x scripts/setup_ubuntu.sh start_premium.sh
./scripts/setup_ubuntu.sh
./start_premium.sh
```

После запуска откройте:

- http://127.0.0.1:8084

## 2) Ручной путь (если нужно)

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip ffmpeg git curl build-essential libffi-dev libssl-dev

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r config/requirements.txt

# при необходимости
source yandex_api_env.sh

python run_app.py
```

## 3) Проверки

```bash
ffmpeg -version
python --version
pytest -q tests/test_api.py
```

## 4) Возможные проблемы

- `ffmpeg: command not found` → `sudo apt install -y ffmpeg`
- Ошибки по Yandex ключам → проверьте `yandex_api_env.sh`
- Если порт занят → запустите после освобождения `8084`

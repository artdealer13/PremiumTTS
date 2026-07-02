@echo off
title Magnolia Studio
cd /d "%~dp0"

if not exist .venv (
    echo Creating virtual environment...
    python -m venv .venv
)

if not exist .venv\Scripts\activate.bat (
    echo Virtual environment was not created.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

if not exist .env (
    if exist .env.example (
        copy .env.example .env >nul
        echo Created .env from .env.example.
        echo Fill in YANDEX_API_KEY and YANDEX_FOLDER_ID.
    ) else (
        echo .env.example was not found.
    )
)

echo Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt

echo.
echo Magnolia Studio is starting.
echo Open: http://127.0.0.1:8000
echo.

start http://127.0.0.1:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
pause

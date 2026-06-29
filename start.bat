@echo off
title Magnolia Studio
cd /d "%~dp0"

if not exist .venv (
    echo Installing for the first time...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    pip install -r requirements.txt
) else (
    call .venv\Scripts\activate.bat
)

echo.
echo  Magnolia Studio
echo  http://127.0.0.1:8000
echo.
start http://127.0.0.1:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
pause

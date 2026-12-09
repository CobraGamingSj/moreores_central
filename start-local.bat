@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Python environment not found.
    echo Follow the setup steps in README.md, then run this file again.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" manage.py migrate --noinput
if errorlevel 1 (
    pause
    exit /b 1
)

".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
pause

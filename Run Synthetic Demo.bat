@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Existing Python environment not found.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" demo_console.py
if errorlevel 1 pause

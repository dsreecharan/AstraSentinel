@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Existing Python environment not found. See README.md.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" plate_inspector.py
if errorlevel 1 pause

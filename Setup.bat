@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1 || (echo Python not found. Install Python 3.10+ with Tk support. & pause & exit /b 1)
python -m venv .venv || (pause & exit /b 1)
.venv\Scripts\python.exe -m pip install -r requirements.txt || (pause & exit /b 1)
where ffmpeg >nul 2>&1 || echo FFmpeg not found. Install with: winget install --id Gyan.FFmpeg -e
.venv\Scripts\python.exe -c "import tkinter, PIL; print('Python GUI dependencies OK')" || (pause & exit /b 1)
echo Setup completed. Open a fresh terminal if FFmpeg was just installed.
pause

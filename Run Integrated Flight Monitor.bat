@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Existing Flight Monitor virtual environment not found. Extract these files into D:\FlightMonitor.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" flight_console.py
if errorlevel 1 pause

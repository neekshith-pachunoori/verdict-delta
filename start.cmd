@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
echo Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.
.venv\Scripts\python.exe -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
exit /b
:fail
echo Setup failed. Check Python 3.12 and your internet connection.
pause
exit /b 1

@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3, 11))"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip --disable-pip-version-check install -q -r requirements.txt
if errorlevel 1 goto failed
echo Open http://127.0.0.1:8011/ in your browser. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8011
if not errorlevel 1 exit /b 0
:failed
echo Startup failed. Check the message above. Python 3.11+ is required.
pause
exit /b 1

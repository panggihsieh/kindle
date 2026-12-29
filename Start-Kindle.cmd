@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import PIL, lunardate" 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
set "open_browser=--open"
if /i "%~1"=="--no-open" set "open_browser="
".venv\Scripts\python.exe" -X utf8 station_server.py --port 8765 %open_browser%
if errorlevel 1 goto failed
exit /b 0
:failed
echo Unable to start Kindle. Check Python 3.10+ and port 8765.
pause
exit /b 1

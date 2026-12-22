@echo off
rem Debug launcher: keeps the console open and prints full traceback
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] .venv not found. Create it first.
  pause
  exit /b 1
)

echo Starting with console attached...
echo.
".venv\Scripts\python.exe" -m desktop.app
echo.
echo Exit code: %errorlevel%
if exist "desktop_error.log" (
  echo.
  echo ---------- desktop_error.log ----------
  powershell -NoProfile -Command "Get-Content -Encoding UTF8 'desktop_error.log'"
)
pause

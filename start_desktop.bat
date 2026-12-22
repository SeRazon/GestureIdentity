@echo off
rem GestureIdentity - launch native client (ASCII only: avoid codepage issues)
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
  echo.
  echo [ERROR] .venv not found. Run in project root:
  echo     python -m venv .venv
  echo     .venv\Scripts\python -m pip install -r requirements-desktop.txt
  echo.
  pause
  exit /b 1
)

if not exist "desktop\app.py" (
  echo.
  echo [ERROR] Put this file in the project root ^(same level as desktop\ and backend\^).
  echo.
  pause
  exit /b 1
)

if exist "desktop_error.log" del /q "desktop_error.log"

start "" "%~dp0.venv\Scripts\pythonw.exe" -m desktop.app

rem A splash appears immediately; if an error log shows up within 3s, startup failed.
ping -n 4 127.0.0.1 >nul 2>&1
if exist "desktop_error.log" (
  echo.
  echo [STARTUP FAILED] details:
  echo ----------------------------------------
  powershell -NoProfile -Command "Get-Content -Encoding UTF8 'desktop_error.log'"
  echo ----------------------------------------
  echo Run start_desktop_debug.bat for full console output.
  echo.
  pause
  exit /b 1
)
exit /b 0

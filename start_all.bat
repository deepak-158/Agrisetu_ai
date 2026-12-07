@echo off
REM AgriSetu AI - starts the backend and the app in two windows
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)
start "AgriSetu backend" cmd /k ""%~dp0start_backend.bat""
echo Waiting 15 seconds for the backend...
timeout /t 15 /nobreak >nul
start "AgriSetu app" cmd /k ""%~dp0start_app.bat""
echo.
echo Two windows opened. The app opens in your browser.
echo Logins:  farmer@demo.in / owner@demo.in  password Demo@1234   ^|   admin@agrisetu.in  Admin@12345
echo To stop: close both windows.
pause

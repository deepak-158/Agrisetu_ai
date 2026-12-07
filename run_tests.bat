@echo off
REM AgriSetu AI - ML and backend test suites
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)
"backend\.venv\Scripts\python.exe" -m pip install -q hypothesis pytest-cov
cd ml
echo ===== AI engine tests =====
"..\backend\.venv\Scripts\python.exe" -m pytest -q
cd ..\backend
echo ===== Backend tests =====
".venv\Scripts\python.exe" -m pytest -q
pause

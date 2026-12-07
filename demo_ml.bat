@echo off
REM AgriSetu AI - only the AI engine, in the terminal (no app needed)
cd /d "%~dp0ml"
if not exist "..\backend\.venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)
"..\backend\.venv\Scripts\python.exe" demo.py %*
pause

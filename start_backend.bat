@echo off
REM AgriSetu AI - backend + AI engine on http://localhost:8000
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)
REM fixed secret so you are not logged out every time the server reloads (local use only)
if not defined JWT_SECRET set "JWT_SECRET=agrisetu-local-dev-secret-change-me-in-production"
echo.
echo  Backend starting...  API docs: http://localhost:8000/docs   (keep this window open)
echo.
".venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
pause

@echo off
REM AgriSetu AI - one-time setup for Windows. Double-click this file.
setlocal
cd /d "%~dp0"
echo.
echo ===== AgriSetu AI setup =====
echo.

REM ---- 1. find Python 3.11 / 3.12 / 3.13 ----
set "PY="
py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11"
if not defined PY py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12"
if not defined PY py -3.13 -c "import sys" >nul 2>&1 && set "PY=py -3.13"
if not defined PY python -c "import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY goto :nopython
echo [1/4] Using Python:
%PY% --version

REM ---- 2. backend virtual environment (re-created if it was made with a wrong Python) ----
cd backend
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 || rmdir /s /q .venv
)
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto :novenv

echo [2/4] Installing Python packages - takes 3-10 minutes the first time...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :pipfail
".venv\Scripts\python.exe" -c "import fastapi, sklearn, xgboost, pandas, reportlab; print('      Python packages OK - scikit-learn', sklearn.__version__)"
if errorlevel 1 goto :pipfail

REM ---- 3. mobile app ----
cd ..\mobile
where npm >nul 2>&1
if errorlevel 1 goto :nonode
echo [3/4] Installing app packages - takes 2-5 minutes the first time...
call npm install
if errorlevel 1 goto :npmfail
if not exist ".env" copy ".env.example" ".env" >nul

echo [4/4] Done.
echo.
echo Next: double-click start_all.bat
echo.
pause
exit /b 0

:nopython
echo ERROR: Python 3.11, 3.12 or 3.13 was not found.
echo Install Python 3.11 from https://www.python.org/downloads/release/python-3119/
echo and tick "Add python.exe to PATH" in the installer. Then run setup.bat again.
pause
exit /b 1
:novenv
echo ERROR: could not create the virtual environment in backend\.venv
pause
exit /b 1
:pipfail
echo.
echo ERROR: Python packages did not install. Send the last 20 lines above to get help.
pause
exit /b 1
:nonode
echo ERROR: Node.js not found. Install Node.js 22 LTS from https://nodejs.org and run setup.bat again.
pause
exit /b 1
:npmfail
echo ERROR: npm install failed. Send the last 20 lines above to get help.
pause
exit /b 1

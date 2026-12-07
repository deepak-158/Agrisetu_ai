@echo off
REM AgriSetu AI - mobile app in the browser (press "a" for Android emulator, or scan the QR with Expo Go)
cd /d "%~dp0mobile"
if not exist "node_modules" call npm install
if not exist ".env" copy ".env.example" ".env" >nul
echo.
echo  App starting... it opens in your browser at http://localhost:8081   (keep this window open)
echo.
call npx expo start --web
pause

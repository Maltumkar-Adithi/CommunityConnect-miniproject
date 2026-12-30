@echo off
title CommunityConnect Server
cd /d "%~dp0"

echo Starting CommunityConnect...
echo Keep this window OPEN while using the website.
echo Close this window (or press Ctrl+C) to stop the server.
echo.

REM Open the browser after 6 seconds so Flask and scikit-learn finish loading
start "" cmd /c "timeout /t 6 /nobreak >nul && start http://127.0.0.1:5000"

"%~dp0venv\Scripts\python.exe" "%~dp0app.py"

echo.
echo Server stopped.
pause

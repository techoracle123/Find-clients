@echo off
rem CLIENTHUNTER AI - stop backend and frontend cleanly.
rem NOTE: never put ( or ) inside echo text within code blocks.
setlocal
cd /d "%~dp0.."

echo === Stopping CLIENTHUNTER AI ===

rem Close our named windows first - allows graceful shutdown.
taskkill /fi "WINDOWTITLE eq CLIENTHUNTER Backend*" /im cmd.exe >nul 2>&1
taskkill /fi "WINDOWTITLE eq CLIENTHUNTER Frontend*" /im cmd.exe >nul 2>&1
timeout /t 2 /nobreak >nul

rem Fallback: force-kill anything still listening on our ports.
for /f "tokens=5" %%p in ('netstat -ano ^| findstr LISTENING ^| findstr ":8000"') do taskkill /pid %%p /f >nul 2>&1
for /f "tokens=5" %%p in ('netstat -ano ^| findstr LISTENING ^| findstr ":5173"') do taskkill /pid %%p /f >nul 2>&1

echo Stopped. Data is safe in backend\data\clienthunter.db
endlocal

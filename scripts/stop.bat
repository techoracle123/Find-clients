@echo off
rem CLIENTHUNTER AI - stop backend and frontend cleanly.
setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo === Stopping CLIENTHUNTER AI ===

rem Stop uvicorn (backend + worker) gracefully via window title first
taskkill /fi "WINDOWTITLE eq CLIENTHUNTER Backend*" /im cmd.exe >nul 2>&1
taskkill /fi "WINDOWTITLE eq CLIENTHUNTER Frontend*" /im cmd.exe >nul 2>&1

rem Fallback: kill listeners on our ports (only our processes)
for /f "tokens=5" %%p in ('netstat -ano ^| findstr "LISTENING" ^| findstr ":8000"') do taskkill /pid %%p /f >nul 2>&1
for /f "tokens=5" %%p in ('netstat -ano ^| findstr "LISTENING" ^| findstr ":5173"') do taskkill /pid %%p /f >nul 2>&1

if exist "scripts\.clienthunter.lock" del "scripts\.clienthunter.lock"

echo Stopped. Data is safe in backend\data\clienthunter.db (SQLite WAL).
endlocal

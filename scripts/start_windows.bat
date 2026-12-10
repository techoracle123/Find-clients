@echo off
rem Start the API (with autonomous discovery) and the dashboard.
rem Safe to double-click twice: a second backend is never started.
setlocal
cd /d "%~dp0\.."
if not exist .venv\Scripts\uvicorn.exe (
  echo Missing Python environment. Run scripts\install_windows.bat first.
  pause
  exit /b 1
)
if not exist frontend\node_modules (
  echo Missing frontend dependencies. Run scripts\install_windows.bat first.
  pause
  exit /b 1
)

netstat -ano | findstr /R /C:"TCP.*:8000 .*LISTENING" >nul
if not errorlevel 1 (
  echo Backend already running on port 8000 - reusing it.
  goto dashboard
)

echo Starting CLIENTHUNTER API and discovery engine...
start "CLIENTHUNTER API" /D "%~dp0..\backend" cmd /k "..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"
timeout /t 3 /nobreak >nul

:dashboard
netstat -ano | findstr /R /C:"TCP.*:5173 .*LISTENING" >nul
if errorlevel 1 (
  start "CLIENTHUNTER Dashboard" /D "%~dp0..\frontend" cmd /k "npm run dev"
  timeout /t 3 /nobreak >nul
)
start "" http://localhost:5173

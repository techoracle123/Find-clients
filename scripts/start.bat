@echo off
rem CLIENTHUNTER AI - start backend (with worker) + frontend dashboard.
setlocal enabledelayedexpansion
cd /d "%~dp0.."

if exist "scripts\.clienthunter.lock" (
  set /p EXISTING_PID=<scripts\.clienthunter.lock
  tasklist /fi "PID !EXISTING_PID!" 2>nul | find "!EXISTING_PID!" >nul
  if not errorlevel 1 (
    echo CLIENTHUNTER AI appears to be already running (PID !EXISTING_PID!).
    echo Use scripts\stop.bat first, or delete scripts\.clienthunter.lock if stale.
    exit /b 1
  )
  del scripts\.clienthunter.lock
)

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Virtual environment missing. Run scripts\install.bat first.
  exit /b 1
)

echo === Starting CLIENTHUNTER AI ===
echo Backend : http://127.0.0.1:8000  (local only - not exposed publicly)
echo Dashboard: http://127.0.0.1:5173

start "CLIENTHUNTER Backend" /min cmd /c ".venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend"
timeout /t 4 /nobreak >nul

start "CLIENTHUNTER Frontend" /min cmd /c "cd frontend && npm run dev"

for /f "tokens=2 delims==;" %%p in ('wmic process where "Name='python.exe'" get ProcessId /value 2^>nul ^| find "="') do (
  echo %%p>scripts\.clienthunter.lock
)

echo.
echo Both processes started. Close this window - they keep running.
echo Health check: scripts\health.bat   Stop: scripts\stop.bat
endlocal

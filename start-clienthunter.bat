@echo off
REM ============================================================
REM  CLIENTHUNTER AI - single Windows startup script
REM  Starts backend (FastAPI :8000) + frontend (Vite :5173)
REM ============================================================
setlocal
cd /d "%~dp0"

echo [1/4] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
  echo ERROR: Python not found. Install Python 3.11+ from python.org and re-run.
  pause
  exit /b 1
)

echo [2/4] Installing backend dependencies...
python -m pip install -r backend\requirements.txt
if errorlevel 1 (
  echo ERROR: dependency install failed. Check your internet connection.
  pause
  exit /b 1
)

echo [3/4] Checking Node.js...
node --version >nul 2>&1
if errorlevel 1 (
  echo ERROR: Node.js not found. Install Node 20+ from nodejs.org and re-run.
  pause
  exit /b 1
)

echo [4/4] Installing frontend dependencies...
cd frontend
call npm install
cd ..

echo.
echo Starting CLIENTHUNTER AI...
echo Dashboard:  http://localhost:5173
echo API:        http://localhost:8000
echo Press Ctrl+C in each window to stop, or close this window after both open.
echo.

start "CLIENTHUNTER Backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --reload --port 8000"
start "CLIENTHUNTER Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 5 >nul
start http://localhost:5173
echo Both services started in separate windows.
pause

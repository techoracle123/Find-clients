@echo off
rem CLIENTHUNTER AI - one-time install (Windows). Safe to re-run.
setlocal
cd /d "%~dp0.."

echo === CLIENTHUNTER AI install ===

where py >nul 2>nul
if %errorlevel%==0 (
  set PY=py -3
) else (
  set PY=python
)

%PY% --version >nul 2>nul
if not %errorlevel%==0 (
  echo [ERROR] Python 3.11+ not found. Install from https://www.python.org/downloads/
  exit /b 1
)

where node >nul 2>nul
if not %errorlevel%==0 (
  echo [ERROR] Node.js not found. Install LTS from https://nodejs.org/
  exit /b 1
)

echo Creating Python virtual environment...
if not exist ".venv" %PY% -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r backend\requirements.txt

echo Installing frontend packages...
cd frontend
call npm install
cd ..

if not exist "backend\.env" (
  copy backend\.env.example backend\.env
  echo Created backend\.env from template. Review it - add keys only if you have them.
)

echo.
echo === Install complete ===
echo Next: run scripts\start.bat
endlocal

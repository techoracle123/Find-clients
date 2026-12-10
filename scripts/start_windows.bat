@echo off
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
start "CLIENTHUNTER API" /D "%~dp0..\backend" cmd /k "..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"
timeout /t 2 /nobreak >nul
start "CLIENTHUNTER Dashboard" /D "%~dp0..\frontend" cmd /k "npm run dev"
timeout /t 3 /nobreak >nul
start "" http://localhost:5173

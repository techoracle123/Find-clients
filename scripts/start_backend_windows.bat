@echo off
rem Start only the CLIENTHUNTER backend (API + autonomous discovery engine).
rem Used by the Windows autostart task. Nothing is sent to any prospect here.
setlocal
cd /d "%~dp0\.."
if not exist .venv\Scripts\uvicorn.exe (
  echo Missing Python environment. Run scripts\install_windows.bat first.
  exit /b 1
)
.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000

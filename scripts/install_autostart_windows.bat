@echo off
rem Register CLIENTHUNTER to start the backend (and therefore the autonomous
rem discovery engine) whenever you log in to Windows.
rem Discovery only runs while the computer is on and the backend is running.
setlocal
cd /d "%~dp0"
if not exist "%~dp0..\.venv\Scripts\uvicorn.exe" (
  echo Install dependencies first: scripts\install_windows.bat
  pause
  exit /b 1
)
schtasks /Create /TN "CLIENTHUNTER AI" /SC ONLOGON /RL LIMITED /F /TR "\"%~dp0start_backend_windows.bat\""
if errorlevel 1 (
  echo Failed to create the scheduled task. Try running this file as Administrator.
  pause
  exit /b 1
)
echo.
echo CLIENTHUNTER will now start automatically when you log in.
echo Discovery runs in the background; open http://localhost:5173 for the dashboard.
echo To undo this: scripts\uninstall_autostart_windows.bat
pause

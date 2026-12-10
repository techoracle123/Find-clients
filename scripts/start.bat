@echo off
rem CLIENTHUNTER AI - start backend with worker + frontend dashboard.
rem NOTE: inside if-blocks, cmd.exe treats unescaped parentheses as syntax.
rem Never put ( or ) inside echo text within a code block.
setlocal
cd /d "%~dp0.."

rem Refuse to double-start: is the backend port already listening?
netstat -ano | findstr LISTENING | findstr ":8000" >nul
if not errorlevel 1 (
  echo [WARN] Port 8000 is already in use - CLIENTHUNTER may already be running.
  echo Check with scripts\health.bat or stop it with scripts\stop.bat.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Virtual environment is missing. Run scripts\install.bat first.
  exit /b 1
)

echo === Starting CLIENTHUNTER AI ===
echo Backend  : http://127.0.0.1:8000  [local only, not exposed publicly]
echo Dashboard: http://127.0.0.1:5173

start "CLIENTHUNTER Backend" /min cmd /c ".venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend"
timeout /t 5 /nobreak >nul

start "CLIENTHUNTER Frontend" /min /d "%CD%\frontend" cmd /c npm run dev

echo.
echo Both processes started in minimized windows. This window can be closed.
echo Next: scripts\health.bat     Stop: scripts\stop.bat
endlocal

@echo off
setlocal
cd /d "%~dp0\.."
echo Installing CLIENTHUNTER AI prerequisites...
if not exist .venv (
  py -3 -m venv .venv
  if errorlevel 1 python -m venv .venv
)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if errorlevel 1 goto :error
cd frontend
call npm install
if errorlevel 1 goto :error
cd ..
echo.
echo Installation complete. Run scripts\start_windows.bat.
pause
exit /b 0
:error
echo Installation failed. Check Python, Node.js and internet connection, then retry.
pause
exit /b 1

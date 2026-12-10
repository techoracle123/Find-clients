@echo off
rem CLIENTHUNTER AI - restore from a backup file. Usage: scripts\restore.bat backups\clienthunter-20260101-120000.db
setlocal
cd /d "%~dp0.."

if "%~1"=="" (
  echo Usage: scripts\restore.bat path\to\backup.db
  exit /b 1
)
if not exist "%~1" (
  echo [FAIL] Backup file not found: %~1
  exit /b 1
)

echo Restoring from %~1 ...
echo A safety copy of the current database is made first (*.pre-restore.bak).
.venv\Scripts\python -c "import sys; sys.path.insert(0,'backend'); from app.db import restore_db; from pathlib import Path; restore_db(Path(r'%~1')); print('Restore complete.')"
if errorlevel 1 (
  echo [FAIL] Restore failed - current database untouched.
  exit /b 1
)
echo [OK] Restore complete. Restart the app with scripts\start.bat
endlocal

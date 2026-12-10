@echo off
rem CLIENTHUNTER AI - consistent online SQLite backup (safe while running).
setlocal
cd /d "%~dp0.."

for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set STAMP=%%d
set DEST=backups\clienthunter-%STAMP%.db

if not exist backups mkdir backups
.venv\Scripts\python -c "import sys; sys.path.insert(0,'backend'); from app.db import backup_db; from pathlib import Path; backup_db(Path(r'%DEST%')); print('Backup written to %DEST%')"
if errorlevel 1 (
  echo [FAIL] Backup failed.
  exit /b 1
)
echo [OK] Backup complete: %DEST%
endlocal

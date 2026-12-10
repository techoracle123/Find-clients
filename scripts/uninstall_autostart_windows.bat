@echo off
rem Remove the CLIENTHUNTER logon task.
setlocal
schtasks /Delete /TN "CLIENTHUNTER AI" /F
if errorlevel 1 (
  echo No autostart task found (or it could not be removed).
) else (
  echo CLIENTHUNTER autostart removed.
)
pause

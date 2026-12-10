@echo off
rem CLIENTHUNTER AI - OPTIONAL: register auto-start at Windows login.
rem This is explicit and reversible. Run as your user (no admin needed).
setlocal
cd /d "%~dp0.."

set SHORTCUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\CLIENTHUNTER-START.lnk

if "%~1"=="remove" (
  if exist "%SHORTCUT%" del "%SHORTCUT%"
  echo [OK] Auto-start removed. CLIENTHUNTER will no longer start at login.
  exit /b 0
)

powershell -NoProfile -Command "$s=(New-Object -COM WScript.Shell).CreateShortcut('%SHORTCUT%'); $s.TargetPath='%~dp0start.bat'; $s.WorkingDirectory='%~dp0..'; $s.Save()"
echo [OK] Auto-start registered: %SHORTCUT%
echo To remove: scripts\register-startup.bat remove
endlocal

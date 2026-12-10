@echo off
rem CLIENTHUNTER AI - health check: backend, database, worker, optional integrations.
setlocal
cd /d "%~dp0.."

echo === CLIENTHUNTER AI health ===

curl -s -o health.tmp http://127.0.0.1:8000/api/health
if errorlevel 1 (
  echo [FAIL] Backend not responding on http://127.0.0.1:8000
  echo        Start it with scripts\start.bat and retry.
  del health.tmp 2>nul
  exit /b 1
)

type health.tmp
echo.
echo [OK] Backend responding. Parse the JSON above:
echo      "db": true            - database reachable
echo      "worker.running"      - discovery worker state
echo      "ollama.available"    - local AI state (optional)
echo      "gmail_configured"    - outreach readiness (requires OAuth setup)
del health.tmp
endlocal

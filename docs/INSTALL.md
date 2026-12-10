# Installation Guide

## Requirements

| Component | Version | Notes |
|---|---|---|
| Python | 3.11+ | https://www.python.org/downloads/ — tick "Add to PATH" on Windows |
| Node.js | 20+ | https://nodejs.org |
| Git | any recent | https://git-scm.com |
| Disk | ~500 MB | + model size if you install Ollama |
| RAM | 8 GB | fine without Ollama; +2–3 GB if running `llama3.2:3b` |

## Windows (recommended one-shot)

```bat
git clone <your-repo-url>
cd Find-clients
start-clienthunter.bat
```

The script installs dependencies, opens two console windows (backend + frontend) and launches http://localhost:5173.

## Windows (manual)

```bat
:: backend
pip install -r backend\requirements.txt
cd backend
python -m uvicorn app.main:app --port 8000

:: frontend — new terminal
cd frontend
npm install
npm run dev
```

## macOS / Linux / WSL

```bash
./start-clienthunter.sh
# or manually:
pip3 install -r backend/requirements.txt
(cd backend && python3 -m uvicorn app.main:app --port 8000) &
(cd frontend && npm install && npm run dev) &
```

## Optional: Ollama (local AI)

1. Install from https://ollama.com
2. `ollama pull llama3.2:3b` (~2 GB — the lightest capable model for 8 GB machines)
3. Ensure it runs at `http://localhost:11434` (default)
4. Verify in **Settings → System health** — the indicator turns green

Without Ollama everything still works; agents fall back to deterministic logic.

## First run

- Database is auto-created at `data/clienthunter.db`
- Runtime folders `data/backups/` and `demos/` are created automatically
- No configuration is required for first use

## Stopping

- Windows: close the two console windows (or Ctrl+C in each)
- POSIX: Ctrl+C in the startup terminal

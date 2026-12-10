# CLIENTHUNTER AI — Setup & Operations Guide

## Prerequisites

- Windows 10/11 (target platform) or Linux/macOS for development
- Python 3.11+ (<https://www.python.org/downloads/>) — tick **Add python.exe to PATH**
- Node.js LTS (<https://nodejs.org/>)
- ~8 GB RAM machine; the app itself uses well under 1 GB without Ollama

## Quick start (Windows)

```bat
scripts\install.bat     :: venv + pip deps + npm deps + creates backend\.env from template
scripts\start.bat       :: starts backend (port 8000, with discovery worker) + dashboard (port 5173)
scripts\health.bat      :: verifies backend, DB, worker state
scripts\stop.bat        :: clean shutdown (data persists in backend\data\clienthunter.db)
```

Dashboard: <http://127.0.0.1:5173> · API: <http://127.0.0.1:8000>

The backend binds **127.0.0.1 only** — nothing is exposed to the network by default.

## Quick start (dev sandbox / Linux)

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
cd frontend && npm run dev        # separate terminal
```

Tests & build:

```bash
.venv/bin/python -m pytest backend/tests -q       # run from repo root via: cd backend && ../.venv/bin/python -m pytest tests/
cd frontend && npm run build                      # tsc + vite production build
```

## Configuration (backend/.env)

Copy `backend/.env.example` → `backend/.env` and fill in **only what you have**.
Everything works with an empty `.env` (RSS + manual sources, no AI, no sending).

| Variable | Purpose | Without it |
|---|---|---|
| `CLIENTHUNTER_LOCAL_TOKEN` | Optional API auth header | API open on localhost |
| `CLIENTHUNTER_TOKEN_ENCRYPTION_KEY` | Fernet key for OAuth tokens | Token storage fails closed |
| `OLLAMA_ENABLED`, `OLLAMA_MODEL` | Local AI analysis | AI disabled; research continues |
| `BRAVE_SEARCH_API_KEY` | Official Brave Search API | Search adapter disabled (honest status) |
| `GMAIL_CLIENT_ID/SECRET` | Gmail OAuth | Sending disabled |

Generate the encryption key:

```bash
.venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

**Never commit `.env`.** It is git-ignored.

## Optional: Ollama (local AI)

1. Install <https://ollama.com> and run it.
2. `ollama pull llama3.1:8b` (or any instruction model you prefer).
3. Set `OLLAMA_ENABLED=true` and `OLLAMA_MODEL=llama3.1:8b` in `backend/.env`.
4. Restart the backend. Check status in Settings → Integrations.

One model is used at a time with bounded queue and timeouts. On failure, analysis
tasks are recorded as `failed` with the error; discovery is unaffected.

## Optional: Gmail outreach (official OAuth only)

1. In [Google Cloud Console](https://console.cloud.google.com/): create a project →
   enable **Gmail API** → **OAuth consent screen** (External, test mode is fine for
   yourself) → **Credentials** → OAuth client ID (Desktop/Web).
2. Set the redirect URI to `http://127.0.0.1:8000/api/outreach/gmail/callback`
   (or whatever `GMAIL_REDIRECT_URI` is).
3. Put `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, and
   `CLIENTHUNTER_TOKEN_ENCRYPTION_KEY` into `backend/.env`; restart.
4. Settings → Integrations shows "configured, not authorised". Send is blocked
   until you complete the consent flow (Outreach page link appears once configured).
5. Set outreach mode to **Approval before send** in Outreach. Drafts require your
   explicit approval; each send enforces daily limits, quiet hours, duplicate
   prevention, and the suppression list.

Sending stays **disabled** while unconfigured/unauthorised — the UI and API say so
plainly. Delivery is reported only on provider confirmation.

## Optional: Brave Search (official API)

Get a key at <https://brave.com/search/api/> (free tier available). Set
`BRAVE_SEARCH_API_KEY`. The adapter never scrapes result pages; quotas and 429s
are surfaced honestly.

## Backup & restore

```bat
scripts\backup.bat                 :: consistent online SQLite backup to backups\
scripts\restore.bat backups\clienthunter-YYYYMMDD-HHMMSS.db
```

Restore makes a `*.pre-restore.bak` safety copy first. Or use Settings → Backup
& restore in the dashboard. Keep `backups\` outside Git (git-ignored).

## Startup registration (optional, reversible)

```bat
scripts\register-startup.bat          :: add Start-menu Startup shortcut
scripts\register-startup.bat remove   :: remove it
```

## Security notes

- Backend binds 127.0.0.1; do not port-forward it.
- Optional `CLIENTHUNTER_LOCAL_TOKEN` gates data endpoints (`X-Local-Token` header;
  save it in Settings → Access control for the dashboard).
- OAuth tokens are Fernet-encrypted at rest; plaintext secrets never touch the DB.
- All mutating actions are written to the audit log (Settings → Audit log).
- Robot policies are respected; only public business pages are researched.

## Offline behaviour

- **Computer asleep/off:** nothing runs; sources report `last_checked_at` stale.
  On restart, interrupted `running` tasks are safely re-queued and the schedule resumes.
- **Backend down, dashboard open:** UI shows "Backend unavailable" — no fake data.
- **Internet down:** each fetch fails into the bounded-retry queue with recorded
  errors; source status shows `degraded` until a fetch succeeds.
- **Ollama down:** AI analyses queue/failed; all non-AI research continues.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `health.bat` says backend not responding | Run `scripts\start.bat`; check the "CLIENTHUNTER Backend" window for errors |
| Port 8000 busy | `netstat -ano | findstr :8000`, stop that PID, or set `CLIENTHUNTER_PORT` |
| Source shows `degraded` | `last_error` in Live Discovery explains it (HTTP status, robots refusal, config) |
| Gmail send returns 503/501 | OAuth not configured/authorised — see the Gmail section |
| npm/pip not found | Reinstall Node.js / Python and reopen the terminal |

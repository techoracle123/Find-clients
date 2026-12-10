# Troubleshooting

## Backend won't start

| Symptom | Fix |
|---|---|
| `ModuleNotFoundError: fastapi` | `pip install -r backend/requirements.txt` |
| `PEP 668 externally-managed-environment` (Linux) | use a venv: `python3 -m venv venv && source venv/bin/activate` then install |
| `address already in use` on :8000 | another process holds the port: change `--port 8001` and update `frontend/vite.config.ts` proxy |
| `no such table: ...` | delete `data/clienthunter.db` only if you can lose data, then restart — `init_db()` recreates schema |

## Frontend won't start

| Symptom | Fix |
|---|---|
| `command not found: vite` | run `npm install` inside `frontend/` |
| Proxy error / 502 on `/api` | backend not running — start it first on :8000 |
| Blank page | open devtools console; run `npx tsc -b` in `frontend/` to see type errors |
| Preview 403 "host not allowed" | `vite.config.ts` must include `allowedHosts: true` (already set) |

## Features returning errors

- **`409: already exists`** on prospect create → duplicate detection working; use a different name or edit the existing record.
- **Outreach says `uncertain` for a prospect** → the prospect is opted out (by design) or has no research to reference.
- **Research: "No website URL on record"** → add the business URL first (Discovery page or prospect edit).
- **Analytics shows 0** → you have no records yet; everything is computed from real data, nothing is faked.

## Ollama

| Symptom | Fix |
|---|---|
| `Connection refused` in health | start Ollama: `ollama serve` (or the desktop app) |
| Model not found | `ollama pull llama3.2:3b`, then set model name in Settings |
| Slow / freezes on 8 GB | use only `llama3.2:3b`; close other AI tools; the app never loads more than one model |

## Data & backups

- Database path: `data/clienthunter.db`
- Backups: `data/backups/`
- Restore always auto-backs-up first — if a restore goes wrong, restore the pre-restore file from `data/backups/`.
- Logs: backend console output (INFO/ERROR) — agent failures appear in `agent_executions.error`.

## Getting a clean slate

1. Stop both servers.
2. Move `data/` aside (or delete — this erases all records).
3. Restart — schema and folders are recreated automatically.

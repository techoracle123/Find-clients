# CLIENTHUNTER AI

Local-first, autonomous **client-discovery and business-opportunity intelligence**
platform. It continuously finds likely buyers for your digital services, investigates
them using legitimate public evidence, preserves contact provenance, qualifies
opportunities with explainable scoring, and shows truthful results in a dashboard.

- **Backend:** FastAPI + SQLite (WAL) with an always-on background discovery worker
- **Dashboard:** React + TypeScript + Vite (SSE real-time updates)
- **Sources:** RSS/Atom feeds, public business directories (terms-permitting),
  manual public URLs, official Brave Search API (optional key)
- **AI:** optional local Ollama analysis — everything works without it
- **Outreach:** Gmail via official OAuth only; sending stays disabled until you
  authorise it. No guessed contacts, no fabricated data, ever.

## Quick start (Windows)

```bat
scripts\install.bat
scripts\start.bat
scripts\health.bat
```

Then open <http://127.0.0.1:5173>. Full guide: [docs/SETUP.md](docs/SETUP.md).

## Docs

| Document | Contents |
|---|---|
| [docs/MASTER_SPEC.md](docs/MASTER_SPEC.md) | Product specification, scoring model, outreach policy |
| [docs/SETUP.md](docs/SETUP.md) | Install, configuration, integrations, backup/restore, troubleshooting |
| [docs/STATUS.md](docs/STATUS.md) | Implementation status, test results, honest acceptance report |

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend && ../.venv/bin/python -m pytest tests -q     # 63 tests
cd frontend && npm install && npm run build              # typecheck + production build
```

Security: backend binds 127.0.0.1 only; secrets live in `backend/.env` (git-ignored);
OAuth tokens are encrypted at rest; all mutations are audited.

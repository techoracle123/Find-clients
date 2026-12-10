# CLIENTHUNTER AI

Local-first business-development workspace: prospect CRM, permitted website research, evidence-labelled intelligence, 0–100 opportunity scoring, outreach drafting, original demo generation, proposal PDFs, follow-up tracking, partnerships, analytics, and guarded autonomous operations.

> **Operational honesty:** discovery supports public OpenStreetMap candidate search, owner-supplied public URLs, CSV import, and manual entry. OSM data is incomplete and requires owner verification; search-engine and commercial-directory harvesting is not connected. Gmail supports OAuth, encrypted local tokens, confirmed sends, and matching-prospect reply polling after you configure a Google OAuth client. WhatsApp, LinkedIn, and Instagram remain draft-only. The default is approval-first and automation is paused.

## Stack and layout

- `frontend/` React + TypeScript + Vite + Tailwind
- `backend/` FastAPI + SQLAlchemy + SQLite
- `backend/app/agents/` seven specialised roles and orchestrator; Ollama optional
- `data/clienthunter.db` SQLite database (ignored by Git)
- `demos/` generated, local-only demo sites (ignored by Git)
- `data/backups/` database backups (ignored by Git)

All prospect, research, scoring, outreach, proposal, follow-up, partnership and audit records persist in SQLite. Ollama is an optional local inference provider. The CRM and manual workflows work without Ollama.

## Requirements

- Python 3.10+
- Node.js 20+
- Optional: Ollama and one lightweight model (for example `llama3.2:3b`)
- No paid API is required for local CRM features.

## Run on Windows

1. Install Python and Node.js if needed.
2. From the repository root, run `scripts\\install_windows.bat` once.
3. Run `scripts\\start_windows.bat`; it opens the API and dashboard in separate windows.
4. Open <http://localhost:5173>. API docs: <http://localhost:8000/docs>.

To use local AI, install Ollama separately, pull one small model, then set Ollama URL/model in Settings. The application checks availability and falls back to deterministic, non-AI behaviour when the model is unavailable.

## Run manually (Linux/macOS/Windows terminals)

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm install
# terminal 1, from repository root:
.venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
# terminal 2:
cd frontend && npm run dev
```

## Core workflow

1. Add a prospect in **Prospects**, import a CSV in **Settings**, or submit URLs in **Discovery**.
2. Open its profile and run research; findings are labelled `verified`, `inferred`, or `unknown`.
3. Score it, prepare an outreach draft, generate an independent concept demo, and create a proposal estimate.
4. Record communications/replies, schedule follow-ups, mark pipeline outcomes, and record actual revenue.
5. Use **Autonomous Operations** for policy controls and the emergency stop. It never reports a send as successful unless the provider confirms it.

The 0–100 score is only a prioritisation estimate. It is not evidence of purchasing intent. Generated demos are independent concepts with fictional sample data, not client systems.

## Safety and integrations

- Default policy: `approval_required`; automation disabled; daily ceiling 15; minimum score 75; quiet hours configured.
- Opt-out status blocks future outreach/sends. Duplicate checks and an audit trail are enabled.
- Human approval is required for pricing/contract/delivery commitments. Public demo deployment is not automatic.
- OpenStreetMap is the only automated business-candidate source currently wired. Search engines, Google Maps, commercial directories, job boards, and social-platform automated messaging are not connected.
- Public website research blocks localhost/private/reserved IP targets and validates redirects; contact details are extracted only when explicitly published in website links. The owner must verify both prospect and contact before sending.
- Gmail connection requires a Google OAuth client and account consent; setup is documented in `docs/GMAIL_SETUP.md`. Autopilot remains opt-in and guarded. Do not send unsolicited messages unless permitted by law and provider terms.

## Backups

Settings → **Create database backup**. Backups are written under `data/backups/`. Restore accepts a SQLite database file and replaces the active database; create a fresh backup first. CSV export is available in Prospects and Settings; CSV import is in Settings.

## Verification

```bash
.venv/bin/pytest backend/tests/test_core.py -q
cd frontend && npm run build
```

Current verified checks: backend tests pass (15 tests) covering the core workflow, opt-out suppression, reply classification, CSV export, guarded sends, OSM discovery with mocked provider responses, database backup/restore, encrypted Gmail token storage, Gmail inbox matching/idempotency, and gated follow-up drafting. The production frontend TypeScript/Vite build succeeds.

Optional external integrations require credentials and cannot be considered connected until verified from the owner's machine: no Gmail account is linked, no real message has been sent by the test suite (provider calls are stubbed), and no live OpenStreetMap request is made in tests.

# CLIENTHUNTER AI

Local-first **autonomous client discovery engine**: it runs in the background, searches your configured markets and industries for businesses that may need digital services, extracts their public contact details, investigates them, scores the opportunity and saves them — without you pressing a search button. The dashboard just shows what it has already found.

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

## What runs automatically

When the backend starts, the discovery engine starts with it:

1. It loads your markets and industries (Settings → *Autonomous discovery*).
2. It keeps a persistent queue of `city × industry` searches in SQLite and runs them one at a time.
3. Each search queries OpenStreetMap (Nominatim + Overpass, with mirror failover), extracts name, website, public email/phone and social links, and saves the business.
4. Duplicates are merged, not re-created; owner-written notes are never overwritten.
5. The next search runs a few seconds later, moving to a different country and industry before repeating an area.
6. If a source fails (502, rate limit, no internet) the job is retried with backoff, the source is marked degraded, and **nothing is invented**.

Controls live on **Overview**: Run one search now, Pause, Resume, live queue, source health and the last job's real counts. The engine does **not** need the dashboard open — only the backend process.

Honest boundaries: it runs only while the computer and backend are on; it does not crawl Google Maps, search engines or commercial directories (those forbid it); it cannot guarantee a lead will buy; and it never sends messages by itself.

## Run on Windows

1. Install Python and Node.js if needed.
2. From the repository root, run `scripts\\install_windows.bat` once.
3. Run `scripts\\start_windows.bat`; it opens the API and dashboard in separate windows. Double-clicking twice reuses the running backend instead of starting a second one.
4. Optional: run `scripts\\install_autostart_windows.bat` so the backend (and therefore discovery) starts automatically every time you log in. Remove it any time with `scripts\\uninstall_autostart_windows.bat`.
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

## Your sending workflow — no Gmail required

CLIENTHUNTER finds and researches businesses and drafts the message; **you send it yourself** from your own email, WhatsApp or LinkedIn account. This path works with zero external credentials.

1. **Find** — Discovery (OpenStreetMap search or public URLs), Prospects (manual entry) or Settings (CSV import).
2. **Research and draft** — on the prospect profile press *Research → Score → Draft outreach*, or run the whole chain at once with *Agent Workflow → full* / *Autonomous Operations → Run one guarded workflow cycle*. Findings stay labelled `verified` / `inferred` / `unknown`; a draft never invents observations.
3. **Copy** — *Copy message* puts the subject and body on your clipboard (opens in your own mail app or chat).
4. **Record** — after sending, press **I sent this myself**. That logs the send, moves the prospect to `contacted`, and schedules the next follow-up `followup_days` ahead (default 3, editable in Settings).
5. **Follow up** — the Follow-up Tracker shows what is due. *Prepare message* drafts the nudge, you send it, then record it. Each prospect gets one chase reminder per recorded send, so nothing loops forever.
6. **Reply** — paste the reply on the prospect profile. It is classified (pricing, proposal, demo, meeting, opt-out…) and a response draft is prepared for you. A reply cancels the outstanding chase reminder and leaves a "review the reply" reminder instead.

Nothing on these screens sends anything: the Gmail adapter is a separate, optional, opt-in path.

Gmail (optional) is only for automating that send step after you connect a Google OAuth client — see `docs/GMAIL_SETUP.md`.

## Discovery configuration

Settings → **Autonomous discovery**:

| Setting | Default | Meaning |
|---|---|---|
| `discovery_markets` | 9 cities (Nigeria, UK, US, Canada, Australia, UAE) | JSON list of `{"country","city","region"}`. Add any city worldwide. |
| `discovery_industries` | 14 industries | What to look for: hotels, schools, real estate, clinics, logistics, law firms… |
| `discovery_interval_seconds` | 45 | Gap between searches (polite to public services). |
| `discovery_revisit_days` | 7 | Don't re-search the same city/industry for a week. |
| `discovery_job_limit` / `discovery_radius_m` | 25 / 6000 | Results per search and search radius. |
| `discovery_low_resource` | off | Slows everything down for an 8 GB machine. |
| `discovery_enabled` / `discovery_paused` | on / off | Global switch and pause control. |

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

Current verified checks: backend tests pass (36 tests) covering the core workflow, opt-out suppression, reply classification, CSV export, guarded sends, OSM discovery with mocked provider responses, database backup/restore, encrypted Gmail token storage, Gmail inbox matching/idempotency, and gated follow-up drafting — including the owner-sends path: recording a manual send logs it, marks the prospect contacted, schedules exactly one follow-up, is idempotent, is blocked for opted-out prospects, and feeds the same follow-up engine as a provider send. The discovery engine is covered by tests for autonomous start-up with no click, single-instance lease and dead-process takeover, interrupted-job recovery, dedupe/merge without data loss, market/industry rotation, Overpass 502 mirror failover, all-mirrors-down reporting with zero fabricated prospects, and source cooldown after repeated failures. The production frontend TypeScript/Vite build succeeds.

Optional external integrations require credentials and cannot be considered connected until verified from the owner's machine: no Gmail account is linked, no real message has been sent by the test suite (provider calls are stubbed), and no live OpenStreetMap request is made in tests.

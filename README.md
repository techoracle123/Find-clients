# CLIENTHUNTER AI

**Autonomous AI-powered client acquisition and business development system** — local-first, ₦0 budget, built for one independent developer who wants to stop manually searching Google Maps, checking businesses, writing messages and chasing follow-ups.

CLIENTHUNTER AI is a working CRM + agent system (not a mockup): it stores real prospects, researches real websites, records real evidence, scores opportunities, prepares outreach **drafts**, generates demo websites, prepares proposal estimates, tracks follow-ups and reports real analytics from the database.

## What it does

| Department | Agent | What it really does |
|---|---|---|
| 1 | **Hunter** | Validates discovery records, flags missing fields, suppresses opted-out prospects |
| 2 | **Intelligence Analyst** | Fetches and analyses the prospect's website (HTTPS, mobile viewport, forms, contact links, SEO basics, booking signals) and records evidence as *verified / inferred / unknown* |
| 3 | **Opportunity Scorer** | Deterministic 0–100 score with full breakdown and explanation |
| 4 | **Outreach Specialist** | Drafts email / LinkedIn / WhatsApp / Instagram / follow-up / video-script / audit messages in 5 styles — **never sends** |
| 5 | **Demo Builder** | Generates real static HTML website concepts in `demos/` with labelled sample data and an "independent concept" disclaimer |
| 6 | **Proposal Specialist** | Builds proposal skeletons with estimate-only pricing and exports PDF |
| 7 | **Follow-up Manager** | Recommends next actions by pipeline status and schedules follow-up tasks |

An **orchestrator** runs the full pipeline (Hunter → Analyst → Scorer → Outreach → optional Demo → Follow-up) and every execution is logged with status, duration and errors.

## Stack

- **Frontend:** React + TypeScript + Vite + Tailwind CSS + Recharts + Lucide
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy, Pydantic
- **Database:** SQLite (`data/clienthunter.db`) — zero config
- **AI:** optional [Ollama](https://ollama.com) (`llama3.2:3b` default). **The app fully works without it** — agents fall back to deterministic rule-based logic
- **No paid APIs, no cloud dependencies, no auto-sending of messages**

## Quick start (Windows)

```bat
start-clienthunter.bat
```

That script installs dependencies, starts the backend on `:8000` and the frontend on `:5173`, and opens the dashboard.

**Manual equivalent:**

```bat
pip install -r backend\requirements.txt
cd backend && python -m uvicorn app.main:app --port 8000
:: new terminal
cd frontend && npm install && npm run dev
```

Open **http://localhost:5173**

### macOS / Linux / WSL

```bash
./start-clienthunter.sh
```

## Your first workflow

1. **Discovery** → paste a real business URL → the Analyst researches it and creates a prospect with evidence.
2. **Prospects** → review, set status, search/filter, export CSV, import CSV.
3. **Intelligence** → read the research report, evidence table, run scoring.
4. **Outreach Prep** → generate personalised drafts, edit, approve, copy — then send **yourself**.
5. **Demo Studio** → generate a concept site, preview it locally.
6. **Proposals** → generate a draft, set your price, export PDF.
7. **Follow-ups / Partnerships / Analytics** → track everything; record actual revenue.
8. **Settings** → backup/restore the database, check system health.

## Non-negotiable safety rules (enforced in code)

- Nothing is ever auto-sent (email, WhatsApp, LinkedIn, Instagram). Drafts only.
- No price negotiation, no contracts, no delivery promises on your behalf.
- Opted-out prospects are suppressed from outreach.
- Evidence is labelled `verified` / `inferred` / `unknown` — nothing is fabricated.
- Demos are labelled independent concepts; no impersonation; no public deploy without approval.
- Website research respects robots/ToS, uses short timeouts, and never bypasses CAPTCHAs or anti-bot controls.

## Tests

```bash
cd backend && python -m pytest tests/ -q
```

Covers health, prospect CRUD, duplicate detection, opt-out suppression, scoring, analytics shape and backup.

## Documentation

- `docs/INSTALL.md` — installation guide (Windows/macOS/Linux)
- `docs/ARCHITECTURE.md` — system design, database schema, API map
- `docs/AGENTS.md` — agent responsibilities, prompts, autonomy model
- `docs/BACKUP.md` — backup & restore procedure
- `docs/TROUBLESHOOTING.md` — common errors and fixes

## Known limitations (honest list)

- **No automated search-engine scraping.** Browser/search integrations (Playwright, Google Places, etc.) require accounts or violate ToS at scale; the discovery engine instead researches URLs you supply from permitted sources. The module is designed so legitimate sources can be added later.
- **Ollama is optional.** Without it, agents use deterministic fallbacks — still real and useful, but less "creative" wording in drafts.
- **Local-only operation.** The system runs while your computer is on; there is no cloud sync.
- **Email sending is not integrated.** By design — you send every message personally.
- **Revenue figures are self-reported** — you record what you actually collected; nothing is forecast or invented.

## License

Private project. All rights reserved.

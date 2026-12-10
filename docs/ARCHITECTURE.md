# Architecture

## High level

```
Browser (React SPA :5173)
   │  /api/*  proxied by Vite
   ▼
FastAPI (:8000)
   ├── routers/      HTTP endpoints
   ├── agents/       7 agents + orchestrator + Ollama client
   ├── research/     website analyser (httpx + regex parsing)
   └── database.py   SQLAlchemy engine/session (SQLite)
   ▼
SQLite  data/clienthunter.db
   └── demos/<slug>/index.html   generated demo sites served by /api/demos/{id}/preview
```

## Backend layout

```
backend/
  app/
    main.py            FastAPI app, CORS, startup init_db, /api/health
    config.py          paths, Ollama URL/model, runtime dir creation
    database.py        engine, SessionLocal, init_db, logging
    models.py          13 SQLAlchemy tables
    schemas.py         Pydantic request/response models
    research/website.py  evidence-based homepage analyser
    agents/
      base.py          Agent base: run() wrapper → AgentExecution log
      ollama_client.py health/generate with graceful None fallback
      hunter.py analyst.py scorer.py outreach.py demo.py
      proposal.py followup.py orchestrator.py
    routers/
      prospects.py     CRUD, dup detection (409), CSV import/export, notes, detail
      agents.py        /api/agents/* run, pipeline, research, score, outreach,
                       demo, proposal, followup, ollama, executions
      discovery.py     POST /api/discovery/research-url
      ops.py           outreach, demos, proposals, follow-ups, partnerships,
                       revenue, analytics, dashboard, daily-report, settings,
                       backup/restore, proposal PDF (fpdf2)
  tests/               pytest (TestClient) suite
```

## Database tables

`prospects`, `evidence`, `research_reports`, `opportunity_scores`,
`outreach_drafts`, `demos`, `proposals`, `follow_ups`, `partnerships`,
`revenue_entries`, `conversation_notes`, `agent_executions`, `app_settings`.

Key relationships: everything links to `prospects.id` (UUID PK). Evidence and
reports carry `prospect_id` + `source_url` + `confidence`. Scores store the full
`breakdown` JSON so every number is explainable.

## Agent execution model

`Agent.run(db, prospect, **kwargs)`:
1. creates an `AgentExecution` row (`running`),
2. calls the subclass `execute()`,
3. updates status (`completed` / `failed`), duration, error text,
4. returns `{"status", "summary", ...}` — the API and orchestrator consume this.

The orchestrator runs Hunter → Analyst → Scorer → Outreach → (Demo) → Follow-up
and aggregates step results; one failing step never aborts the rest.

## AI integration

`ollama_client.py` probes `GET /api/tags` on startup of each AI-using call.
If unreachable it returns `None`; every agent then uses its deterministic path.
Structured JSON is requested from the model where available, but parsing is
defensive — malformed model output falls back rather than crashing.

## Frontend layout

```
frontend/src/
  api.ts            typed fetch wrapper around every endpoint
  App.tsx           shell + 13-page navigation (sidebar, mobile select)
  components/ui.tsx Stat/Empty/ErrorBox/Section/CopyBtn/useAsync
  pages/            Overview Discovery Prospects Intelligence Scoring
                    Outreach DemoStudio Proposals FollowUps Partnerships
                    Analytics AgentActivity Settings
```

Vite dev server proxies `/api` → `localhost:8000`, so the SPA and API share
one origin in development.

## Design decisions

- **SQLite** over Postgres: zero-config, single-file backups, fits local-first.
- **No Alembic yet**: schema is created via `init_db()`; for v1 this keeps setup
  to one command. Migration tooling can be layered on without changing models.
- **Deterministic scoring** instead of LLM scoring: scores must be reproducible
  and explainable; the LLM only (optionally) improves wording.
- **Demo = static HTML**: previewable without a build step, deployable later to
  Cloudflare Pages only with owner approval.

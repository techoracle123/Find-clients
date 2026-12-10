# CLIENTHUNTER AI — Implementation Status

**Date:** 2026-12-10 · **Branch:** `arena/4872af64-find-clients` · **Status: core platform complete; full acceptance NOT VERIFIED (2 blockers, see §7)**

## 1. Audit findings (Phase 1)

The repository at the base commit (`2616be3`) contained **only `README.md`** — the
FastAPI backend, worker, frontend, and scripts described in the task brief did not
exist in this checkout. Rather than substitute an unrelated scaffold, the full
CLIENTHUNTER AI architecture described in `docs/MASTER_SPEC.md` was implemented in
this repository: `backend/` (FastAPI + SQLite + worker + adapters + research +
scoring + Ollama + outreach policy engine), `frontend/` (React/TS/Vite dashboard),
`scripts/` (Windows operations), `docs/` (spec, setup, status).

## 2. What changed and where

| Area | Location | Contents |
|---|---|---|
| Config | `backend/app/config.py`, `backend/.env.example` | All settings/secrets from env; fail-closed secret storage |
| Persistence | `backend/app/db.py` | SQLite (WAL), full schema, migrations (`schema_meta`), online backup/restore, interrupted-task recovery, audit log |
| Extraction | `backend/app/extraction.py` | HTML/JSON-LD/meta parsing; **observed-only** email/phone extraction (mailto/tel links; free-mail flagged); job-posting detection |
| Dedup/merge | `backend/app/dedup.py` | Normalised name/domain matching; evidence-preserving merge (never overwrites known values with empties) |
| Provenance | `backend/app/research.py` | Per-field status `verified/observed/inferred/unavailable`; evidence rows (URL, HTTP status, hash); contacts recorded only when observed |
| Scoring | `backend/app/scoring.py` | Explainable 0–100, weights 25/20/15/15/10/10/5, bands 80/60/40/20 (hot/high/medium/low/very_low), missing evidence scored conservatively, persisted factor explanations |
| Source adapters | `backend/app/adapters/` | `rss`, `manual`, `directory` (robots.txt enforced, same-host links), `brave_search` (official API only, honest disabled state without key); availability check, rate limit, timeout, bounded retries w/ backoff, last-success/error status |
| Worker | `backend/app/worker.py` | Starts with backend, independent of dashboard; bounded queue, claim/finish with backoff retries, duplicate-URL suppression, source scheduling, safe recovery of `running` tasks |
| AI | `backend/app/ollama_client.py` | Optional local Ollama; availability check, one model at a time, validated structured JSON, invalid output → `failed`; research continues without it |
| Outreach | `backend/app/main.py`, `backend/app/secrets_store.py` | Modes research/draft/approval/auto; emergency stop, daily limit, quiet hours, duplicate prevention, suppression list, audit; Gmail official OAuth flow with Fernet-encrypted tokens; send stays disabled (503/501) until real OAuth is authorised |
| API | `backend/app/main.py` | ~40 endpoints incl. SSE `/api/events`, CSV import/export, filtering/sorting/pagination, backup/restore, audit |
| Dashboard | `frontend/src/` | Overview, Live Discovery, All Prospects (+ detail: evidence, provenance, score factors, recommended services, history), High Potential, Contacts, Intelligence, Outreach, Settings — all data from the backend, genuine empty states, SSE updates |
| Windows ops | `scripts/` | `install/start/stop/health/backup/restore/register-startup` .bat; lock file prevents concurrent launch; auto-start is explicit + reversible |
| Tests | `backend/tests/` | 63 tests: scoring arithmetic & bands, extraction, dedup/merge, adapters (mocked), research pipeline (mocked HTTP), Ollama validation, worker queue/recovery/retries, API incl. outreach gating/emergency stop/backup-restore/local token |
| Docs | `docs/` | `MASTER_SPEC.md`, `SETUP.md`, this file |

## 3. Exact commands used

```bash
# environment
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt pytest
cd frontend && npm install

# tests (all backend suites)
cd backend && ../.venv/bin/python -m pytest tests/ -q        # 63 passed

# frontend production build (tsc strict + vite)
cd frontend && npm run build                                 # success, 191.65 kB js

# start backend (auto-starts discovery worker)
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend

# start dashboard (proxies /api to backend; SSE live)
cd frontend && npm run dev                                   # http://127.0.0.1:5173
```

Windows: `scripts\install.bat` → `scripts\start.bat` → `scripts\health.bat`
(`stop.bat`, `backup.bat`, `restore.bat`, `register-startup.bat [remove]`).

## 4. Test results & warnings

- **63/63 backend tests pass** (unit, API, DB, worker, adapter, research pipeline).
- **Frontend `npm run build` passes** (TypeScript strict; no errors).
- FastAPI `on_event` deprecation warnings (startup/shutdown) — cosmetic, not yet
  migrated to lifespan context; noted as low-priority cleanup.
- One runtime warning (BeautifulSoup parsing Atom as HTML) was found in live logs
  and fixed (warning class filtered; HTML parser remains adequate for extraction).
- **Live Windows run found a real batch bug (2026-12-10):** `scripts\start.bat`
  failed on a real Windows machine with `. was unexpected at this time.` — cause:
  an unescaped `)` inside `echo` text within an `if (...)` code block closed the
  block at parse time (plus a fragile `wmic`/nested-quote PID loop). Both scripts
  were rewritten defensively (port-check locking instead of wmic/lock-file,
  zero parentheses in block-scoped echo text) and `.gitattributes` now forces
  CRLF for `*.bat`. `install.bat` and `health.bat` ran successfully on the same
  machine before the fix. Re-verification of `start.bat` on Windows is pending
  user confirmation.

## 5. Real integrations vs mocks — explicit separation

**Really connected and exercised (live HTTP from this environment):**

| Integration | What was verified live |
|---|---|
| RSS/Atom source adapter (real public feed: `github.com/.../commits/main.atom`) | Source check HTTP 200, status `healthy`, real entries fetched by the worker, full pipeline: discover → research → extract → evidence → provenance → score factors → prospect persisted |
| Manual research pipeline (real page fetch of the discovered URL) | Real extraction with honest statuses (`business_name=observed`, `official_site=verified`, missing fields `unavailable`), evidence hash + HTTP status stored |
| SQLite backup/restore (API) | Live backup file written to `backups/`, restore round-trip preserves data, bad path → HTTP 404 |
| Interrupted-task recovery | A `running` task re-queued at startup: worker message `running (recovered 1 interrupted task(s))` |
| Dev preview proxy + SSE | `/api` proxied through Vite, `/api/events` stream live |

**Mock-tested only (NOT live-verified):** directory adapter (robots + link
extraction), Brave Search adapter (parses real API response shape; **no API key
available**, so no live query), Gmail OAuth exchange (code path + encryption
tested via unit tests; **no Google credentials available**), Ollama analysis
(validation + fail-closed behaviour tested; Ollama not installed here).

## 6. Acceptance workflow (10 steps)

| # | Step | Result |
|---|---|---|
| 1 | Start app from clean install | **PASS** (fresh venv, fresh DB, clean start; `install.bat`/`start.bat` authored but *not executed on Windows* — see blocker C) |
| 2 | Backend + worker start automatically | **PASS** (worker auto-starts with uvicorn; dashboard-independent) |
| 3 | Enabled sources checked; real status reported | **PASS** (live source: `check` → HTTP 200, status `healthy`, `last_success_at` recorded; failure → `degraded` + `last_error`) |
| 4 | Real **businesses** discovered with public data + provenance | **NOT VERIFIED** — blocker A. Pipeline verified end-to-end against a real permitted feed (a GitHub commit feed, used purely as connectivity test — its entries are commits, not businesses, and were honestly labelled in the demo). Real business-directory/announcement sources must be added by the owner under the source's terms; sandbox egress cannot reach business directories |
| 5 | Evidence-backed research + score factors persisted | **PASS** (live: evidence with URL/HTTP/hash; 7 factors with points+explanations persisted) |
| 6 | Duplicates merge without losing evidence | **PASS** (live: re-research of same URL kept both evidence rows and all provenance history; prospect count unchanged) |
| 7 | Dashboard reflects DB; useful with no data | **PASS** (all pages read backend data; genuine empty states; build+preview verified) |
| 8 | Close dashboard → backend continues; restart → recovery | **PASS** (worker is a backend thread; restart recovery demonstrated step 6 above; data persists) |
| 9 | Authorised communication with real provider credentials | **NOT VERIFIED** — blocker B. Sending correctly stays disabled (503/501 with clear message); OAuth setup path fully implemented and documented |
| 10 | Backup/restore + security safeguards | **PASS** (live backup/restore; 127.0.0.1 binding; optional local-token gate tested; encrypted token storage tested; audit log live) |

**Full completion is NOT claimed.** Steps 4, 9 and the Windows-host run remain open.

## 7. Blockers and next actions

- **A — Real business sources (step 4).** Sandbox egress is restricted to GitHub
  and package registries; real business directories/search cannot be reached from
  here, and directory terms must be confirmed by the owner.
  *Next action:* on the target machine, add an RSS feed of a business/announcement
  source you are permitted to use (or a directory listing you have rights to), run
  `scripts\health.bat`, and confirm prospects arrive with provenance. For search,
  obtain a Brave Search key (`BRAVE_SEARCH_API_KEY`).
- **B — Gmail OAuth (step 9).** No Google Cloud credentials/consent available here.
  *Next action:* follow `docs/SETUP.md` § Gmail (create OAuth client, set
  `GMAIL_CLIENT_ID/SECRET` + `CLIENTHUNTER_TOKEN_ENCRYPTION_KEY`, authorise via the
  Outreach page, send one approved test message and confirm provider delivery).
- **C — Windows host.** No Windows machine available in this environment; the
  `.bat` scripts are authored to spec but unexecuted.
  *Next action:* run `scripts\install.bat`, `start.bat`, `health.bat` on the
  8 GB Windows target and resolve any environment issues via `docs/SETUP.md`
  troubleshooting.

## 8. Required provider credentials / setup

| Integration | Required | Set in | Status |
|---|---|---|---|
| Ollama (optional AI) | Local install + model | `OLLAMA_ENABLED`, `OLLAMA_MODEL` | Optional; works without |
| Brave Search (optional) | API key (https://brave.com/search/api/) | `BRAVE_SEARCH_API_KEY` | Adapter disabled without it (by design) |
| Gmail outreach | Google Cloud OAuth client + Gmail API enabled | `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `CLIENTHUNTER_TOKEN_ENCRYPTION_KEY` | Sending disabled until authorised |
| Local API token (optional) | Any secret string | `CLIENTHUNTER_LOCAL_TOKEN` | Gates data endpoints |

## 9. Known risks & limitations

- Website-quality assessment is heuristic (viewport/contact markers in fetched
  HTML); it is labelled as observation, never as a deep audit. Anything not
  inspected is reported as not tested.
- Scores depend on evidence volume; early prospects score conservatively by design.
- Directory adapter is intentionally conservative (robots.txt hard-fail, same-host
  links only, low defaults); some legitimate directories may need per-source
  configuration — never ToS-violating scraping.
- SSE is one-way (server→UI); actions use REST, so no WebSocket complexity.
- `automatic_limited` outreach mode is policy-limited and still requires an
  authorised provider; it will refuse to send without one. Owner approval is
  required for any contractual/pricing content (documented policy, enforced by
  mode choice + audit trail; enforcement of "approval for negotiations" is
  procedural around the approval step).
- FastAPI `on_event` deprecation warnings (cosmetic).

## 10. Windows operations quick reference

| Task | Command |
|---|---|
| Install | `scripts\install.bat` |
| Start (backend+worker+dashboard) | `scripts\start.bat` |
| Stop (clean) | `scripts\stop.bat` |
| Health | `scripts\health.bat` |
| Backup (online, consistent) | `scripts\backup.bat` → `backups\clienthunter-<timestamp>.db` |
| Restore | `scripts\restore.bat backups\clienthunter-<timestamp>.db` (makes `*.pre-restore.bak` first) |
| Auto-start at login | `scripts\register-startup.bat` |
| Remove auto-start | `scripts\register-startup.bat remove` |

Offline behaviour: sources record errors and retry with backoff; interrupted
tasks re-queue on restart; the dashboard shows "Backend unavailable" instead of
fake data; Ollama outage never blocks research.

# CLIENTHUNTER AI — Master Specification

**Version 1.0 · local-first build**

## 1. Product goal

CLIENTHUNTER AI is a **local-first, autonomous client-discovery and business-opportunity
intelligence platform**. Its primary responsibility is to:

1. Continuously find likely buyers for the owner's digital services,
2. Investigate them using legitimate public evidence,
3. Preserve contact provenance,
4. Qualify opportunities with explainable scores, and
5. Show truthful results in the dashboard.

It is **not** primarily a CRM, job board, website builder, or chatbot.

## 2. Non-negotiable engineering rules

1. **No fabrication.** Never invent prospects, contacts, research, source connectivity,
   AI results, metrics, messages, delivery, replies, conversions, or revenue.
2. **No fake integrations.** An integration is "operational" only after its real,
   permitted connection has been implemented and verified. Mock tests are not
   live-provider verification.
3. **Respect provider terms, law, robots.txt, privacy, quotas, and rate limits.**
   No CAPTCHA/auth/anti-bot bypassing.
4. **No sensitive private data, no guessed emails/phones.** Only observed public evidence.
5. **Local security:** 127.0.0.1 binding by default, no hardcoded credentials, encrypted
   token storage, input validation, audit logs, optional local token gate.
6. **Worker independence:** the discovery worker runs with the backend, not the browser;
   it recovers interrupted tasks and keeps researching when Ollama is absent.
7. **Windows-friendly:** ~8 GB RAM target, bounded queues/concurrency, conservative
   request pacing, efficient SQLite (WAL).
8. **Honesty about blockers:** where real completion needs credentials, provider
   approval, quota, or a Windows machine, the setup path is implemented and the
   acceptance step is marked NOT VERIFIED with the exact blocker.

## 3. Discovery architecture

- Modular **source adapters** (see `backend/app/adapters/`):
  - `rss` — RSS/Atom feeds (news, announcements, launches, public service requests).
  - `manual` — owner-submitted public business URLs.
  - `directory` — owner-configured public business-directory listing pages
    (owner must confirm the directory's terms permit automated access; robots.txt
    is always respected; same-host links only).
  - `brave_search` — official Brave Search API only (key required; disabled without it).
  No search-engine scraping is performed.
- Every adapter has: availability check (`check`), provenance-preserving discovery
  (`discover`), rate limits, timeouts, bounded retries with backoff, last
  success/error status, and schedule.
- **Job vacancies are excluded** from the primary prospect pipeline.
- Business identity is validated before a prospect is created; the original source
  evidence is retained.

## 4. Data model & provenance

Every extracted field carries a status:

| Status | Meaning |
|---|---|
| `verified` | Structured (e.g. JSON-LD) evidence on the business's own official domain |
| `observed` | Extracted from an actually fetched public page; not independently verified |
| `inferred` | Hypothesis — never promoted to verified |
| `unavailable` | No public evidence found |

Evidence rows keep source URL, fetch time, HTTP status, and content hash.
Duplicates merge by normalized name/domain **without discarding evidence**.

## 5. Scoring (explainable, 0–100)

Maximum weights:

| Factor | Max |
|---|---|
| Digital need | 25 |
| Commercial suitability | 20 |
| Activity | 15 |
| Service compatibility | 15 |
| Buying signals | 10 |
| Contact accessibility | 10 |
| Evidence reliability | 5 |
| **Total** | **100** |

**Score bands (fixed):**

| Score | Band |
|---|---|
| 80–100 | Hot |
| 60–79 | High |
| 40–59 | Medium |
| 20–39 | Low |
| 0–19 | Very Low |

Missing/uncertain evidence scores conservatively (partial credit, explained in the
factor row). A score is **prioritisation, not a prediction of a sale**.

## 6. AI analysis (optional)

- Local **Ollama** only, one model at a time, bounded queue, timeout + one retry.
- Structured JSON output validated against a schema; invalid output is recorded
  as `failed`, never stored as fact.
- If Ollama is missing/unavailable: research and persistence continue; queued/failed
  analyses are surfaced in Intelligence and prospect detail.

## 7. Outreach policy (authorised communication only)

- **Gmail first**, official OAuth flow only; tokens stored Fernet-encrypted
  (`CLIENTHUNTER_TOKEN_ENCRYPTION_KEY`). Sending stays **disabled** until OAuth is
  configured and authorised — and delivery is only reported on provider confirmation.
- Modes: `research_only` → `draft_only` → `approval_before_send` → `automatic_limited`.
- Hard requirements: emergency stop, daily limit, quiet hours, duplicate prevention,
  opt-out suppression list, audit history, stop-on-reply/stop-on-opt-out, pause on
  complaints/provider warnings. Owner approval required for contracts, binding
  promises, unusual pricing, negotiations.
- Never bulk-spam, never evade provider limits, never claim unconfirmed delivery.

## 8. Dashboard pages

Overview · Live Discovery · All Prospects · High Potential · Contacts · Intelligence ·
Outreach · Settings. All metrics come from persisted data; empty states are genuine.
Prospect detail shows sources, evidence, field verification, score factors,
recommended services, and history. Real-time updates use SSE.

## 9. Operations (Windows)

`scripts/install.bat`, `start.bat`, `stop.bat`, `health.bat`, `backup.bat`,
`restore.bat`, `register-startup.bat [remove]` (explicit, reversible login
auto-start). Offline behaviour: worker pauses at the source level (errors recorded,
bounded retries); nothing is fabricated when offline.

## 10. Acceptance workflow

See `docs/STATUS.md` § Acceptance for the 10-step workflow and per-step status.
Full completion requires a permitted, configured real source and the target
Windows environment.

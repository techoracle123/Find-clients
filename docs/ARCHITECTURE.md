# Architecture and operational boundaries

## Components

FastAPI owns the API and runs a lightweight scheduler. SQLAlchemy persists records in a local SQLite file. Agent classes share one optional Ollama client/model; agents can use deterministic fallbacks if inference is unavailable. Vite serves the React/TypeScript UI in development and proxies `/api` and `/demos` to the local backend.

## Workflow

Manual/CSV/owner-supplied URL → prospect record → permitted website research → evidence + report → score → draft → optional independent demo and estimate → owner-recorded communication/reply → follow-up → outcome/revenue.

Manual outreach is a first-class path, not a fallback: recording a send the owner performed themselves (`POST /api/outreach/{id}/record-sent`, or the legacy `PATCH /outreach/{id}?status=recorded`) writes a `sent` communication log, moves the prospect to `contacted`, schedules one pending follow-up (`followup_days`, default 3), and writes an audit entry. Re-recording is idempotent, opted-out prospects are refused, and follow-up drafts are prepared on demand from the tracker (`POST /api/followups/{id}/prepare-draft`) using the same eligibility rules as the scheduler. Owner reminders such as "Review reply and response draft" are never auto-cancelled or auto-chased by the scheduler.

The orchestrator can run individual roles or a full workflow. Each agent execution is persisted for inspection. The scheduler processes new records, but outbound sends remain gated by policy and provider configuration.

## Data integrity

- Verified observations require observable evidence/source references.
- Inferred findings are hypotheses; unknown findings remain explicit.
- Score explains its weighted components and does not establish buying intent.
- Application analytics derive from saved records only.
- Duplicate detection uses normalized business name/location checks and exact website checks.
- Database backups, CSV exchange, audit records and generated demo files are local.

## Safeguards

Approval-first is the default, autopilot is opt-in, global emergency stop blocks sends, and policy checks include score threshold, quiet hours, daily cap, Gmail status, duplicate/suppression checks. Non-email channels are drafts only. No CAPTCHA, access-control or rate-limit bypass is implemented.

## Connected sources and known limitations

OpenStreetMap candidate discovery uses Nominatim geocoding + Overpass queries with bounded radii, result caps, request spacing and attribution. It is incomplete community data, not a verified lead feed. Search engines, Google Maps, commercial directories and job boards are not connected. Manual business URLs remain supported.

Gmail OAuth code exchange, single-use state validation, encrypted local token persistence, refresh, provider-confirmed sending, limited inbox polling, and idempotent reply classification are implemented. They require the owner’s Google Cloud OAuth client, consent, and local environment configuration. Gmail replies are matched only against existing prospect emails, and the app prepares a response draft rather than answering automatically. Gmail scopes may require Google verification/test-user setup. WhatsApp/LinkedIn/Instagram sends and inbox reads are not implemented. Public demo deployment is not implemented.

Ollama is optional; role-specific local AI is used for draft writing when the configured model is installed. Other workflows use deterministic, evidence-bound logic when Ollama is not available.

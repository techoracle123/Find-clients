# Agent Documentation

## The seven agents

### 1. Hunter (`agents/hunter.py`)
**Job:** validate a discovery record before it enters the pipeline.
- Flags missing website/source (unverified leads stay `uncertain`).
- Suppresses prospects marked `opted_out`.
- Tags `discovery_method` and `source_url`.
- Never invents a business: no name, URL or contact is generated.

### 2. Intelligence Analyst (`agents/analyst.py` + `research/website.py`)
**Job:** investigate a prospect's digital presence.
- Fetches the homepage (10s timeout, one request, no retries storm).
- Observes: HTTPS, title, viewport meta, contact links, forms, phone/email,
  social links, booking keywords, content length, basic SEO (title/description).
- Writes every observation as an `Evidence` row with `confidence`:
  - `verified` — directly observed in the fetched HTML/headers
  - `inferred` — reasonable hypothesis (e.g. "no booking form observed on the
    homepage" → booking process may be manual)
  - `unknown` — could not be established (fetch failed, JS-only page)
- Produces a `ResearchReport`: business description, infrastructure, weaknesses,
  recommended service, decision-maker role, approach strategy.
- **Failure mode:** if the URL is missing or unreachable it says so plainly and
  limits the report to supplied fields.

### 3. Opportunity Scorer (`agents/scorer.py`)
**Job:** deterministic 0–100 prioritisation score.
| Component | Max points |
|---|---|
| Digital problem | 25 |
| Business activity | 20 |
| Commercial fit | 20 |
| Decision-maker access | 15 |
| Service fit | 10 |
| Buying signals | 10 |

Bands: 80–100 high, 60–79 medium, 40–59 low, <40 deprioritise.
Stores `breakdown` + `explanation`. Explicitly **not** proof of purchasing intent.

### 4. Outreach Specialist (`agents/outreach.py`)
**Job:** personalised drafts — never sends.
- Channels: email, linkedin, whatsapp, instagram, followup, video_script, audit.
- Styles: professional, friendly, direct, consultative, partnership.
- Every message must reference a real observation from research/evidence.
- **Hard rule:** `opted_out` prospects return `uncertain` with no draft.
- No fabricated relationships, testimonials or conversations.

### 5. Demo Builder (`agents/demo.py`)
**Job:** generate a real, original static website concept.
- Writes `demos/<slug>/index.html` (self-contained HTML/CSS/JS, sample data).
- Industry templates: hotel, school, real estate, logistics, agency,
  consultancy, healthcare, retail, generic.
- Banner: "INDEPENDENT DEMONSTRATION CONCEPT — not affiliated with X".
- Status flow: `generated → approved → (deployed)` — deployment always manual.

### 6. Proposal Specialist (`agents/proposal.py`)
**Job:** proposal skeleton from verified research.
- Sections: challenge, solution, scope, deliverables, stages, timeline,
  payment milestones, maintenance, assumptions, exclusions, next steps.
- Pricing: estimate-only, owner sets the final number.
- PDF export via fpdf2 (`/api/proposals/{id}/pdf`, latin-1 safe encoding).

### 7. Follow-up Manager (`agents/followup.py`)
**Job:** recommend and schedule next actions by pipeline status.
- Maps each status → recommended action (e.g. `reply_received` → respond
  personally within 24h; `proposal_prepared` → check in after 3 days).
- `?create_task=true` writes a `follow_ups` row.
- Never sends anything; suppresses opted-out prospects.

## Orchestrator

`run_pipeline(db, prospect_id, include_demo=False)` runs agents 1→2→3→4→(5)→7
sequentially. Each step's `status` (`completed`/`uncertain`/`failed`) and
summary are aggregated: `5 steps, 0 failed`.

## Autonomy model (enforced)

| Operation | Autonomy |
|---|---|
| Discover / research / score / draft / demo / propose | automatic |
| Send any message | **owner only** |
| Negotiate price, sign, deploy, take payment | **owner only** |
| Opted-out prospect | hard-suppressed everywhere |

## Ollama

- Default: `http://localhost:11434`, model `llama3.2:3b` (configurable in Settings).
- `GET /api/agents/ollama` reports availability.
- If unavailable: every agent falls back to deterministic logic; a banner in
  Settings shows "rule-based fallback active".
- One model at a time — never load multiple models (8 GB RAM constraint).

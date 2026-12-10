# Backup & Restore

## What is backed up

The single SQLite file `data/clienthunter.db` contains everything: prospects,
evidence, research reports, scores, outreach drafts, demos metadata, proposals,
follow-ups, partnerships, revenue, agent executions and settings.

Generated demo HTML lives in `demos/` — copy that folder separately if you want
to keep demo projects (they are reproducible by regenerating).

## Create a backup

**Via dashboard:** Settings → Backup & restore → "Create backup now"

**Via API:**

```bash
curl -X POST http://localhost:8000/api/backup
```

Backups are written to `data/backups/clienthunter-backup-YYYYMMDD-HHMMSS.db`
and listed with `GET /api/backups`.

**Manual:** copy `data/clienthunter.db` while the backend is stopped (safest).

## Restore

**Via dashboard:** Settings → Backup & restore → Restore (confirmation required)

**Via API:**

```bash
curl -X POST http://localhost:8000/api/restore \
  -H 'Content-Type: application/json' \
  -d '{"backup": "clienthunter-backup-20261210-120000.db"}'
```

Safety behaviour:
1. A **pre-restore backup** of the current database is taken automatically.
2. The chosen backup replaces the live database.
3. Restart the backend afterwards if data looks stale (it caches connections).

## Recommended schedule

- Before every major change (CSV import, experiment, upgrade).
- Weekly if you use it daily: just click "Create backup now" each Friday.
- Copy `data/backups/` to an external drive or private cloud folder — the
  backups are local files; nothing is uploaded anywhere.

## Verify a backup

```bash
python -c "import sqlite3; c=sqlite3.connect('data/backups/<file>.db'); print(c.execute('select count(*) from prospects').fetchone())"
```

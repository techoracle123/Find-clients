import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, Stat } from '../components/ui'

function ago(iso?: string | null) {
  if (!iso) return 'never'
  const diff = Date.now() - new Date(iso).getTime()
  if (diff < 0) return `in ${Math.round(-diff / 60000)} min`
  if (diff < 60000) return `${Math.max(1, Math.round(diff / 1000))}s ago`
  if (diff < 3600000) return `${Math.round(diff / 60000)} min ago`
  return `${Math.round(diff / 3600000)}h ago`
}

export default function Overview() {
  const [s, setS] = useState<any>(null)
  const [activity, setActivity] = useState<any[]>([])
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState('')
  const timer = useRef<number | null>(null)

  const load = useCallback(() => {
    Promise.all([api.discoveryStatus(), api.discoveryActivity(12)])
      .then(([st, act]) => { setS(st); setActivity(act); setErr('') })
      .catch((e) => setErr(e.message))
  }, [])

  useEffect(() => {
    load()
    timer.current = window.setInterval(load, 5000)
    return () => { if (timer.current) window.clearInterval(timer.current) }
  }, [load])

  const act = async (label: string, fn: () => Promise<any>) => {
    setBusy(label); setErr(''); setMsg('')
    try { const r = await fn(); setMsg(r?.note || (r?.ran ? `Ran a discovery job: ${r.created ?? 0} new prospect(s).` : 'Done.')); load() }
    catch (e: any) { setErr(e.message) }
    setBusy('')
  }

  if (err && !s) return <ErrorBox message={err} />
  if (!s) return <p className="text-muted">Connecting to the discovery engine…</p>

  const t = s.totals
  const engine = s.engine
  const source = s.sources?.find((x: any) => x.source === 'openstreetmap')
  const engineState = !engine.enabled ? 'disabled' : !engine.running ? 'stopped' : s.cooldown ? 'cooling down' : 'running'
  const tone = engineState === 'running' ? 'green' : engineState === 'cooling down' ? 'amber' : 'red'

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Discovery Engine</h1>
          <p className="text-muted text-sm">
            CLIENTHUNTER searches for potential customers on its own while the backend is running.
            Everything below is read from your database — no placeholder numbers.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button disabled={!!busy} onClick={() => act('now', api.runDiscoveryNow)}
            className="bg-accent text-ink font-semibold px-4 py-2 rounded disabled:opacity-50">
            {busy === 'now' ? 'Searching…' : 'Run one search now'}
          </button>
          {engine.enabled && !s.cooldown
            ? <button disabled={!!busy} onClick={() => act('pause', api.pauseDiscovery)} className="border border-line px-4 py-2 rounded">Pause</button>
            : <button disabled={!!busy} onClick={() => act('resume', api.resumeDiscovery)} className="border border-emerald-500/40 text-emerald-300 px-4 py-2 rounded">Resume</button>}
        </div>
      </div>

      {err && <ErrorBox message={err} />}
      {msg && <p className="text-emerald-300 text-sm">{msg}</p>}

      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <Stat label="Prospects" value={t.prospects} sub={`${t.new_today} new today`} />
        <Stat label="High potential" value={t.high_potential} sub={`score ≥ ${t.score_threshold}`} />
        <Stat label="Contacts found" value={t.contacts_found} sub="public email or phone" />
        <Stat label="No website" value={t.without_website} sub="possible web work" />
        <Stat label="Countries" value={t.countries} sub={`${s.industries.length} industries tracked`} />
      </div>

      <div className="grid md:grid-cols-3 gap-4">
        <Card title="Engine">
          <p className="text-sm">Status: <Badge tone={tone as any}>{engineState}</Badge></p>
          <p className="text-xs text-muted mt-2">
            {engineState === 'running'
              ? `Searching automatically every ${Math.round(45)}s or so. You can close the dashboard; it keeps going.`
              : engineState === 'cooling down'
                ? s.cooldown
                : engineState === 'disabled'
                  ? 'Discovery is switched off in Settings (discovery_enabled = false).'
                  : 'The engine thread is not running. Restart the backend.'}
          </p>
          <ul className="text-xs text-muted mt-3 space-y-1">
            <li>Last job started: {ago(engine.last_cycle_at)}</li>
            <li>Next job: {ago(engine.next_cycle_at)}</li>
            <li>Queue: {s.queue.queued} waiting · {s.queue.done} done · {s.queue.failed} failed</li>
          </ul>
          {s.cooldown && <p className="text-xs text-amber-300 mt-2">{s.cooldown}</p>}
        </Card>

        <Card title="Source health">
          <p className="text-sm">OpenStreetMap: <Badge tone={source?.status === 'ok' ? 'green' : source?.status === 'degraded' ? 'amber' : 'red'}>{source?.status || 'not used yet'}</Badge></p>
          <p className="text-xs text-muted mt-2">Last success: {ago(source?.last_success_at)}</p>
          <p className="text-xs text-muted">Last cycle added: {source?.last_results ?? 0} prospect(s)</p>
          {source?.last_error && <p className="text-xs text-red-300 mt-2 break-words">{source.last_error}</p>}
          <p className="text-xs text-muted mt-3">Public Overpass mirrors are tried in order; a 502 or timeout moves to the next mirror and retries later. No internet means no new prospects — never invented ones.</p>
        </Card>

        <Card title="Last job">
          {s.last_run ? (
            <div className="text-sm space-y-1">
              <p className="text-xs text-muted break-words">{s.last_run.note}</p>
              <p>Candidates: <b>{s.last_run.candidates_found}</b></p>
              <p>New prospects: <b>{s.last_run.prospects_created}</b></p>
              <p>Already known: <b>{s.last_run.duplicates_skipped}</b></p>
              <p className={s.last_run.errors ? 'text-red-300' : 'text-muted'}>Errors: {s.last_run.errors}</p>
              <p className="text-xs text-muted">{ago(s.last_run.finished_at)}</p>
            </div>
          ) : <Empty message="No discovery job has run yet." />}
        </Card>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Latest prospects" action={<Link className="text-accent text-sm" to="/prospects">View all →</Link>}>
          {s.latest_prospects.length === 0 ? <Empty message="Nothing discovered yet. If this stays empty, check that you have internet access — the engine will retry on its own." /> :
            s.latest_prospects.map((p: any) => (
              <div key={p.id} className="flex justify-between gap-3 py-2 border-b border-line last:border-0">
                <div className="min-w-0">
                  <Link to={`/prospects/${p.id}`} className="font-medium hover:text-accent">{p.business_name}</Link>
                  <p className="text-xs text-muted truncate">{p.industry || '—'} · {p.city || p.country || '—'} · {p.email || p.phone || 'no public contact yet'}</p>
                </div>
                <Badge tone={p.verification_status === 'verified' ? 'green' : p.verification_status === 'partially_verified' ? 'amber' : 'slate'}>
                  {p.verification_status}
                </Badge>
              </div>
            ))}
        </Card>

        <Card title="Discovery activity">
          {activity.length === 0 ? <Empty message="No jobs yet." /> :
            activity.map((j: any) => (
              <div key={j.id} className="py-2 border-b border-line last:border-0 text-sm">
                <div className="flex justify-between gap-2">
                  <span className="truncate">{j.city}, {j.country} · {j.industry}</span>
                  <Badge tone={j.status === 'done' ? 'green' : j.status === 'failed' ? 'red' : j.status === 'running' ? 'sky' : 'amber'}>{j.status}</Badge>
                </div>
                <p className="text-xs text-muted">
                  {j.status === 'done'
                    ? `${j.candidates_found} found · ${j.prospects_created} new · ${j.duplicates_skipped} already known`
                    : j.last_error ? j.last_error : `queued${j.next_attempt_at ? ` · retry ${ago(j.next_attempt_at)}` : ''}`}
                </p>
              </div>
            ))}
        </Card>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Where prospects come from">
          {s.top_countries.length === 0 ? <Empty message="No countries yet." /> :
            s.top_countries.map((c: any) => (
              <div key={c.name} className="flex justify-between py-1.5 text-sm"><span>{c.name}</span><Badge tone="sky">{c.count}</Badge></div>
            ))}
        </Card>
        <Card title="Industries discovered">
          {s.top_industries.length === 0 ? <Empty message="No industries yet." /> :
            s.top_industries.map((c: any) => (
              <div key={c.name} className="flex justify-between py-1.5 text-sm"><span>{c.name}</span><Badge tone="sky">{c.count}</Badge></div>
            ))}
        </Card>
      </div>
    </div>
  )
}

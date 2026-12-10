import { useEffect, useState } from 'react'
import { api } from '../api'
import type { AdapterInfo, Source, Task, WorkerState } from '../types'

interface DiscoveryData {
  worker: WorkerState
  tasks: Task[]
  sources: Array<Partial<Source>>
}

const EMPTY_FORM = {
  name: '', adapter_type: 'rss', feed_url: '', url: '', listing_url: '', query: '',
  keywords: '', market: 'Nigeria', country: 'Nigeria', industry: '',
  schedule_minutes: '360', rate_limit_per_min: '6', timeout_sec: '15', max_retries: '2',
}

export default function Discovery({ refresh }: { refresh: number }) {
  const [data, setData] = useState<DiscoveryData | null>(null)
  const [adapters, setAdapters] = useState<AdapterInfo[]>([])
  const [presets, setPresets] = useState<Array<{ label: string; adapter_type: string; feed_url: string; note: string }>>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ ...EMPTY_FORM })
  const [manualUrl, setManualUrl] = useState('')
  const [msg, setMsg] = useState('')

  const load = () => {
    api.discovery().then(setData).catch((e) => setError(String(e)))
    api.adapterInfo().then((r) => { setAdapters(r.adapters); setPresets(r.presets ?? []) }).catch(() => {})
  }
  useEffect(load, [refresh])

  const act = async (label: string, fn: () => Promise<unknown>) => {
    setBusy(label); setMsg(''); setError('')
    try { await fn(); setMsg(`${label} OK`); load() }
    catch (e) { setError(`${label} failed: ${e}`) }
    finally { setBusy('') }
  }

  const submitForm = async () => {
    const config: Record<string, string> = {}
    if (form.adapter_type === 'rss') config.feed_url = form.feed_url
    if (form.adapter_type === 'manual') config.url = form.url
    if (form.adapter_type === 'directory') config.listing_url = form.listing_url
    if (form.adapter_type === 'brave_search') config.query = form.query || form.keywords
    await act('Create source', () => api.createSource({
      name: form.name, adapter_type: form.adapter_type, config,
      keywords: form.keywords, market: form.market, country: form.country,
      industry: form.industry,
      schedule_minutes: Number(form.schedule_minutes) || 360,
      rate_limit_per_min: Number(form.rate_limit_per_min) || 6,
      timeout_sec: Number(form.timeout_sec) || 15,
      max_retries: Number(form.max_retries) || 2,
    }))
    setShowForm(false); setForm({ ...EMPTY_FORM })
  }

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }))

  if (error && !data) return <div className="error-banner">{error}</div>
  if (!data) return <div className="muted">Loading…</div>

  return (
    <>
      <h1 className="page-title">Live Discovery</h1>
      <p className="page-sub">Background worker runs independently of this dashboard. Source status, queue, and errors are reported truthfully.</p>
      {error && <div className="error-banner">{error}</div>}
      {msg && <div className="info-banner">{msg}</div>}

      <div className="card">
        <h3>Worker</h3>
        <div className="row">
          {data.worker.running
            ? <span className="badge healthy">running</span>
            : <span className="badge degraded">stopped</span>}
          <span className="muted small-text">{data.worker.message}</span>
          <span className="spacer" />
          {data.worker.running
            ? <button className="secondary" disabled={!!busy} onClick={() => act('Pause worker', api.pauseWorker)}>Pause worker</button>
            : <button className="success" disabled={!!busy} onClick={() => act('Resume worker', api.resumeWorker)}>Resume worker</button>}
        </div>
        <div className="muted small-text mt">
          Processed {data.worker.tasks_processed} task(s) · {data.worker.errors} error(s) ·
          last tick {data.worker.last_tick_at ?? '—'}
        </div>
      </div>

      <div className="card mt">
        <div className="row">
          <h3 style={{ margin: 0 }}>Sources</h3>
          <span className="spacer" />
          <button onClick={() => setShowForm(true)}>+ Add source</button>
        </div>
        {data.sources.length === 0 ? (
          <div className="empty mt">
            <div className="big">No sources configured — so nothing can be discovered yet</div>
            The worker only checks sources you add here; it never invents prospects or crawls
            sites you have not authorised. Add an RSS feed, a public directory listing, or
            submit public business URLs below. Discovery then runs automatically.
          </div>
        ) : (
          <table className="mt">
            <thead>
              <tr><th>Name</th><th>Type</th><th>Status</th><th>Last checked</th><th>Last error</th><th /></tr>
            </thead>
            <tbody>
              {data.sources.map((s) => (
                <tr key={s.id}>
                  <td>{s.name}<div className="muted small-text">{s.keywords}</div></td>
                  <td><span className="badge medium">{s.adapter_type}</span></td>
                  <td><span className={`badge ${s.status ?? 'unchecked'}`}>{s.status ?? 'unchecked'}</span>
                    {s.last_success_at && <div className="muted small-text">ok {s.last_success_at.slice(0, 16).replace('T', ' ')}</div>}
                  </td>
                  <td className="muted small-text">{s.last_checked_at ? s.last_checked_at.slice(0, 16).replace('T', ' ') : '—'}</td>
                  <td className="small-text" style={{ color: 'var(--red)' }}>{s.last_error || '—'}</td>
                  <td>
                    <div className="row">
                      <button className="small secondary" disabled={!!busy} onClick={() => act(`Check source ${s.id}`, () => api.checkSource(s.id!))}>Check</button>
                      <button className="small" disabled={!!busy} onClick={() => act(`Run source ${s.id}`, () => api.runSource(s.id!))}>Run</button>
                      <button className="small danger" disabled={!!busy} onClick={() => act(`Delete source ${s.id}`, () => api.deleteSource(s.id!))}>Delete</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card mt">
        <h3>Submit a public URL for research</h3>
        <div className="row">
          <input placeholder="https://example-business.com" value={manualUrl} onChange={(e) => setManualUrl(e.target.value)} style={{ maxWidth: 420 }} />
          <button disabled={!!busy || !manualUrl.trim()} onClick={async () => {
            await act('Create source', () => api.createSource({
              name: manualUrl.slice(0, 60), adapter_type: 'manual', config: { url: manualUrl.trim() },
            }))
            setManualUrl('')
          }}>Research URL</button>
        </div>
        <div className="muted small-text mt">Only public business pages. The worker extracts business identity and public contact evidence with provenance.</div>
      </div>

      <div className="card mt">
        <h3>Task queue (recent 50)</h3>
        {data.tasks.length === 0 ? (
          <div className="muted small-text">Queue empty.</div>
        ) : (
          <table>
            <thead><tr><th>ID</th><th>Type</th><th>Status</th><th>Attempts</th><th>Error</th><th>Updated</th></tr></thead>
            <tbody>
              {data.tasks.map((t) => (
                <tr key={t.id}>
                  <td>{t.id}</td><td>{t.type}</td>
                  <td><span className={`badge ${t.status}`}>{t.status}</span></td>
                  <td>{t.attempts}/{t.max_attempts}</td>
                  <td className="small-text" style={{ color: 'var(--red)' }}>{t.error || '—'}</td>
                  <td className="muted small-text">{t.updated_at.slice(0, 16).replace('T', ' ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showForm && (
        <div className="modal-backdrop" onClick={() => setShowForm(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2>Add discovery source</h2>
            <label>Adapter</label>
            <select value={form.adapter_type} onChange={set('adapter_type')}>
              {adapters.map((a) => <option key={a.type} value={a.type}>{a.name} ({a.cost}{a.key_required ? ', key required' : ''})</option>)}
            </select>
            {adapters.filter((a) => a.type === form.adapter_type).map((a) => (
              <div className="muted small-text" key={a.type} style={{ marginTop: 6 }}>{a.description}</div>
            ))}
            {presets.length > 0 && (
              <div style={{ marginTop: 10 }}>
                <label>Quick-start presets (click to fill — nothing is enabled automatically)</label>
                <div className="row">
                  {presets.filter((p) => p.adapter_type === form.adapter_type).map((p) => (
                    <button key={p.label} type="button" className="small secondary" title={p.note} onClick={() => {
                      const kw = form.keywords.trim().split(/\s*,\s*/).filter(Boolean).join('+') || form.market.trim().split(/\s+/).join('+')
                      const url = p.feed_url.includes('{keywords}')
                        ? p.feed_url.replace('{keywords}', kw || 'small+business')
                        : p.feed_url
                      setForm((f) => ({
                        ...f, adapter_type: p.adapter_type, feed_url: url,
                        name: f.name || p.label, url: f.url || (p.adapter_type === 'manual' ? url : f.url),
                      }))
                    }}>{p.label}</button>
                  ))}
                </div>
                <div className="muted small-text" style={{ marginTop: 6 }}>
                  Presets are templates from public RSS endpoints. Confirm the source's terms
                  suit your use, keep schedules conservative, and leave the keywords field empty
                  when the URL already filters (news-search presets).
                </div>
              </div>
            )}
            <label>Name</label>
            <input value={form.name} onChange={set('name')} placeholder="Kano business news" />
            {form.adapter_type === 'rss' && <><label>Feed URL</label><input value={form.feed_url} onChange={set('feed_url')} placeholder="https://example.com/feed" /></>}
            {form.adapter_type === 'manual' && <><label>Public URL</label><input value={form.url} onChange={set('url')} placeholder="https://business.example" /></>}
            {form.adapter_type === 'directory' && <><label>Directory listing URL</label><input value={form.listing_url} onChange={set('listing_url')} placeholder="https://directory.example/listings" /></>}
            {form.adapter_type === 'brave_search' && <><label>Search query</label><input value={form.query} onChange={set('query')} placeholder="bakery Kano" /></>}
            <label>Keywords (comma-separated, optional filter)</label>
            <input value={form.keywords} onChange={set('keywords')} placeholder="bakery, restaurant, hotel" />
            <div className="row">
              <div style={{ flex: 1 }}><label>Market</label><input value={form.market} onChange={set('market')} /></div>
              <div style={{ flex: 1 }}><label>Country</label><input value={form.country} onChange={set('country')} /></div>
            </div>
            <div className="row">
              <div style={{ flex: 1 }}><label>Schedule (minutes)</label><input value={form.schedule_minutes} onChange={set('schedule_minutes')} /></div>
              <div style={{ flex: 1 }}><label>Rate limit / min</label><input value={form.rate_limit_per_min} onChange={set('rate_limit_per_min')} /></div>
            </div>
            <div className="row end mt">
              <button className="secondary" onClick={() => setShowForm(false)}>Cancel</button>
              <button disabled={!form.name.trim() || !!busy} onClick={submitForm}>Create source</button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}

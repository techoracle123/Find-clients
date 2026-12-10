import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function Discovery() {
  const [sources, setSources] = useState<any[]>([])
  const [urls, setUrls] = useState('')
  const [country, setCountry] = useState('Nigeria')
  const [industry, setIndustry] = useState('')
  const [city, setCity] = useState('')
  const [radius, setRadius] = useState(5000)
  const [result, setResult] = useState<any>(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [report, setReport] = useState<any>(null)
  const [signal, setSignal] = useState({ prospect_id: '', signal_type: 'expansion', description: '' })
  const [signals, setSignals] = useState<any[]>([])
  const [engine, setEngine] = useState<any>(null)

  const load = () => {
    api.discoverySources().then(setSources).catch(() => {})
    api.dailyReport().then(setReport).catch(() => {})
    api.signals().then(setSignals).catch(() => {})
    api.discoveryStatus().then(setEngine).catch(() => {})
  }
  useEffect(load, [])

  const run = async () => {
    setBusy(true); setErr('')
    try {
      const list = urls.split('\n').map((u) => u.trim()).filter(Boolean)
      const r = await api.discoveryRun({ urls: list, country, industry })
      setResult(r); load()
    } catch (e: any) { setErr(e.message) }
    setBusy(false)
  }

  const discoverOsm = async () => {
    setBusy(true); setErr(''); setResult(null)
    try { const r = await api.discoverOsm({ city, country, industry, radius_m: radius, limit: 40 }); setResult(r); load() }
    catch (e: any) { setErr(e.message) }
    setBusy(false)
  }

  const addSignal = async () => {
    try {
      await api.addSignal(Number(signal.prospect_id), signal.signal_type, signal.description)
      setSignal({ prospect_id: '', signal_type: 'expansion', description: '' }); load()
    } catch (e: any) { setErr(e.message) }
  }

  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Discovery — The Hunter</h1>
        <p className="text-muted text-sm">Discovery also runs automatically in the background. Use the controls below only for a one-off targeted search. CLIENTHUNTER never scrapes Google Maps/search engines (terms + anti-bot) and never invents businesses.</p></div>
      {err && <ErrorBox message={err} />}
      {engine && (
        <Card title="Background engine">
          <p className="text-sm">
            Status: <Badge tone={engine.engine.enabled && engine.engine.running ? 'green' : 'amber'}>
              {engine.engine.enabled ? (engine.engine.running ? 'running' : 'stopped') : 'disabled'}
            </Badge>
            {' '}· Queue: {engine.queue.queued} waiting · {engine.queue.done} done · {engine.queue.failed} failed
            {' '}· Prospects: {engine.totals.prospects} ({engine.totals.new_today} today)
          </p>
          <p className="text-xs text-muted mt-1">
            {engine.cooldown || engine.sources?.[0]?.last_error || 'No recent source errors. Discovery keeps cycling through your configured markets and industries.'}
          </p>
        </Card>
      )}
      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Discover nearby business candidates (OpenStreetMap)">
          <p className="text-xs text-muted mb-2">Queries public OSM data around the selected city. Results are incomplete candidates, not verified leads. Respect provider usage; outreach needs independent verification.</p>
          <div className="grid grid-cols-2 gap-2">
            <input className="bg-ink border border-line rounded p-2" value={city} onChange={(e) => setCity(e.target.value)} placeholder="City (required)" />
            <input className="bg-ink border border-line rounded p-2" value={country} onChange={(e) => setCountry(e.target.value)} placeholder="Country (required)" />
            <input className="bg-ink border border-line rounded p-2" value={industry} onChange={(e) => setIndustry(e.target.value)} placeholder="Industry (e.g. school, hotel)" />
            <select className="bg-ink border border-line rounded p-2" value={radius} onChange={(e) => setRadius(Number(e.target.value))}>
              <option value={2000}>2 km radius</option><option value={5000}>5 km radius</option><option value={10000}>10 km radius</option><option value={15000}>15 km radius</option>
            </select>
          </div>
          <button disabled={busy} onClick={discoverOsm} className="mt-3 bg-accent text-ink font-semibold px-4 py-2 rounded disabled:opacity-50">{busy ? 'Searching OSM…' : 'Find OSM candidates'}</button>
          {result?.attribution && <p className="text-xs text-muted mt-2">{result.attribution} · Area: {result.geocoded_area}</p>}
          {result?.created?.map((p: any) => <p key={p.id} className="text-xs py-1"><b>#{p.id} {p.business_name}</b>{p.website ? ` · ${p.website}` : ' · website not listed in OSM'} · <a className="text-accent" target="_blank" rel="noreferrer" href={p.source_url}>OSM source ↗</a></p>)}
          {result?.merged?.map((p: any) => <p key={`m${p.id}`} className="text-xs py-1 text-muted"><b>#{p.id} {p.business_name}</b> — {p.reason}</p>)}
          {result?.notice && <p className="text-amber-300 text-xs mt-2">{result.notice}</p>}
        </Card>
        <Card title="Research public business URLs">
          <label className="text-xs text-muted">One public website URL per line</label>
          <textarea className="w-full bg-ink border border-line rounded p-2 mt-1" rows={4} value={urls} onChange={(e) => setUrls(e.target.value)} placeholder={"https://example-hotel.com\nhttps://example-school.ng"} />
          <div className="grid grid-cols-2 gap-2 mt-2">
            <input className="bg-ink border border-line rounded p-2" value={country} onChange={(e) => setCountry(e.target.value)} placeholder="Country" />
            <input className="bg-ink border border-line rounded p-2" value={industry} onChange={(e) => setIndustry(e.target.value)} placeholder="Industry" />
          </div>
          <button disabled={busy} onClick={run} className="mt-3 bg-accent text-ink font-semibold px-4 py-2 rounded disabled:opacity-50">
            {busy ? 'Researching…' : 'Discover businesses'}
          </button>
          {result && (
            <div className="mt-3 text-sm">
              <p>Created: {result.created?.length ?? 0} · Skipped: {result.skipped?.length ?? 0}</p>
              {result.notice && <p className="text-amber-300 mt-1">{result.notice}</p>}
              {(result.skipped || []).map((s: any, i: number) => <p key={i} className="text-muted text-xs">{s.url} — {s.reason}</p>)}
            </div>
          )}
        </Card>
        <Card title="Discovery sources (honest status)">
          {sources.map((s: any) => (
            <div key={s.id} className="py-2 border-b border-line last:border-0">
              <div className="flex justify-between"><span className="font-medium">{s.name}</span>
                <Badge tone={s.status === 'connected' || s.status === 'available' ? 'green' : 'amber'}>{s.status}</Badge></div>
              <p className="text-xs text-muted">{s.note}</p>
            </div>
          ))}
        </Card>
      </div>
      <Card title="Daily intelligence report (real records only)">
        {report ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
            <p>New opportunities (24h): <b>{report.new_opportunities_24h}</b></p>
            <p>New buying signals: <b>{report.new_buying_signals_24h}</b></p>
            <p>Needs investigation: <b>{report.needs_investigation}</b></p>
            <p>Follow-ups due: <b>{report.followups_due}</b></p>
            <div className="col-span-full">
              <p className="text-muted text-xs">Strongest prospects: {report.strongest_prospects.map((s: any) => `#${s.prospect_id} (${s.score})`).join(', ') || 'none yet'}</p>
            </div>
          </div>
        ) : <Empty message="No report data." />}
      </Card>
      <Card title="Record a buying signal (expansion, launch, hiring, request…)">
        <div className="grid md:grid-cols-4 gap-2">
          <input className="bg-ink border border-line rounded p-2" placeholder="Prospect ID" value={signal.prospect_id} onChange={(e) => setSignal({ ...signal, prospect_id: e.target.value })} />
          <select className="bg-ink border border-line rounded p-2" value={signal.signal_type} onChange={(e) => setSignal({ ...signal, signal_type: e.target.value })}>
            <option value="expansion">Expansion</option><option value="launch">New launch</option>
            <option value="hiring">Hiring developers</option><option value="request">Public request</option>
            <option value="partnership">Seeking partner</option>
          </select>
          <input className="bg-ink border border-line rounded p-2 md:col-span-1" placeholder="Description + source" value={signal.description} onChange={(e) => setSignal({ ...signal, description: e.target.value })} />
          <button onClick={addSignal} className="bg-accent text-ink font-semibold px-4 py-2 rounded">Save signal</button>
        </div>
        {signals.map((s: any) => <p key={s.id} className="text-sm py-1">#{s.id} · {s.signal_type} · {s.description} <span className="text-muted text-xs">({s.created_at?.slice(0, 10)})</span></p>)}
      </Card>
    </div>
  )
}

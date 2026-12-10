import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

const jsonKeys = ['target_industries', 'target_countries', 'preferred_services', 'channels']
export default function Settings() {
  const [settings, setSettings] = useState<Record<string,string>>({})
  const [health, setHealth] = useState<any>(null)
  const [gmail, setGmail] = useState<any>(null)
  const [backups, setBackups] = useState<any[]>([])
  const [logs, setLogs] = useState<any[]>([])
  const [err, setErr] = useState('')
  const [message, setMessage] = useState('')
  const [restoreFile, setRestoreFile] = useState<File | null>(null)
  const load = () => Promise.all([api.settings(), api.health(), api.gmailStatus(), api.backups(), api.logs()])
    .then(([s,h,g,b,l]) => { setSettings(s); setHealth(h); setGmail(g); setBackups(b); setLogs(l) }).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  const save = async (key: string, value: string) => {
    setErr(''); setMessage('')
    try { await api.updateSetting(key, value); setSettings({ ...settings, [key]: value }); setMessage(`${key} saved.`) }
    catch (e: any) { setErr(e.message) }
  }
  const backup = async () => { try { const r = await api.backup(); setMessage(`Backup created: ${r.backup} (${r.size_bytes} bytes)`); load() } catch(e:any) { setErr(e.message) } }
  const importCsv = async (file?: File) => {
    if (!file) return
    const fd = new FormData(); fd.append('file', file)
    try { const r = await fetch('/api/import/prospects-csv', { method: 'POST', body: fd }); const body = await r.json(); if (!r.ok) throw new Error(body.detail || 'Import failed'); setMessage(`CSV import complete: ${body.created} created, ${body.skipped} skipped.`) }
    catch(e:any) { setErr(e.message) }
  }
  const restore = async () => {
    if (!restoreFile || !confirm('Restore replaces the current database. Create a backup first. Continue?')) return
    const fd = new FormData(); fd.append('file', restoreFile)
    try { const r = await fetch('/api/restore', { method: 'POST', body: fd }); const body = await r.json(); if (!r.ok) throw new Error(body.detail || 'Restore failed'); setMessage(body.note); }
    catch(e:any) { setErr(e.message) }
  }
  const connectGmail = async () => {
    try { const r = await api.gmailConnect(); if (r.auth_url) window.open(r.auth_url, '_blank', 'noopener,noreferrer'); setMessage(r.note || 'Gmail connection initiated.') }
    catch(e:any) { setErr(e.message) }
  }
  if (!health && !err) return <p className="text-muted">Loading settings…</p>
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Settings & System Health</h1><p className="text-muted text-sm">Local-first configuration persists in SQLite. AI optional; CRM remains usable without Ollama.</p></div>
      {err && <ErrorBox message={err} />}{message && <p className="text-emerald-300 text-sm break-all">{message}</p>}
      <Card title="System health">
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-sm">
          {Object.entries(health || {}).filter(([k]) => ['backend','database','ollama','model','status'].includes(k)).map(([k,v]: any) => <div key={k} className="bg-ink rounded p-3"><p className="text-muted capitalize">{k}</p><Badge tone={v === 'ok' || v === true ? 'green' : k === 'ollama' && !v ? 'amber' : 'sky'}>{String(v ?? '—')}</Badge></div>)}
        </div>
        <p className="text-xs text-muted mt-2">Ollama model: {health?.model || 'not configured'}. Health is checked live from the backend.</p>
      </Card>
      <Card title="Local AI (Ollama)">
        <div className="grid md:grid-cols-2 gap-3">
          <label className="text-xs text-muted">Ollama URL<input className="block w-full bg-ink border border-line rounded p-2 mt-1" defaultValue={settings.ollama_url} onBlur={(e) => save('ollama_url', e.target.value)} /></label>
          <label className="text-xs text-muted">Model<input className="block w-full bg-ink border border-line rounded p-2 mt-1" defaultValue={settings.ollama_model} onBlur={(e) => save('ollama_model', e.target.value)} /></label>
        </div>
      </Card>
      <Card title="Autonomous discovery — markets & services">
        <p className="text-xs text-muted mb-2">
          The engine searches these city/industry combinations automatically, one job every
          {settings.discovery_interval_seconds || 45}s, spreading across countries before repeating an area.
          Give it a wide list — it rotates through all of it, then revisits after
          {settings.discovery_revisit_days || 7} days.
        </p>
        <div className="grid md:grid-cols-2 gap-3">
          <label className="text-xs text-muted">Markets (JSON: one object per city, with country/city keys)
            <textarea rows={6} className="block w-full bg-ink border border-line rounded p-2 mt-1 font-mono text-xs"
              defaultValue={settings.discovery_markets} onBlur={(e) => { try { JSON.parse(e.target.value); save('discovery_markets', e.target.value) } catch { setErr('discovery_markets must be valid JSON') } }} />
          </label>
          <label className="text-xs text-muted">Industries / services to look for (JSON list)
            <textarea rows={6} className="block w-full bg-ink border border-line rounded p-2 mt-1 font-mono text-xs"
              defaultValue={settings.discovery_industries} onBlur={(e) => { try { JSON.parse(e.target.value); save('discovery_industries', e.target.value) } catch { setErr('discovery_industries must be valid JSON') } }} />
          </label>
          {[['discovery_interval_seconds', 'Seconds between jobs'], ['discovery_queue_depth', 'Queued jobs to keep ready'],
            ['discovery_revisit_days', 'Days before revisiting an area'], ['discovery_job_limit', 'Max results per search'],
            ['discovery_radius_m', 'Search radius (metres)']].map(([k, label]) => (
            <label key={k} className="text-xs text-muted">{label}
              <input className="block w-full bg-ink border border-line rounded p-2 mt-1" defaultValue={settings[k]} onBlur={(e) => save(k, e.target.value)} />
            </label>
          ))}
        </div>
        <div className="flex items-center gap-2 mt-3">
          <button className="text-xs border border-line px-3 py-1.5 rounded"
            onClick={() => save('discovery_low_resource', settings.discovery_low_resource === 'true' ? 'false' : 'true')}>
            Low-resource mode: {settings.discovery_low_resource === 'true' ? 'ON' : 'OFF'}
          </button>
          <span className="text-xs text-muted">Slows the engine down for an 8 GB machine (≥120s between searches).</span>
        </div>
      </Card>
      <Card title="Business preferences">
        <div className="grid md:grid-cols-2 gap-3">
          {['revenue_target_monthly','default_currency','followup_days'].map((k) => <label key={k} className="text-xs text-muted">{k.replace(/_/g, ' ')}<input className="block w-full bg-ink border border-line rounded p-2 mt-1" defaultValue={settings[k]} onBlur={(e) => save(k, e.target.value)} /></label>)}
          {jsonKeys.filter(k => k !== 'channels').map((k) => <label key={k} className="text-xs text-muted">{k.replace(/_/g, ' ')} (JSON)<textarea className="block w-full bg-ink border border-line rounded p-2 mt-1" rows={3} defaultValue={settings[k]} onBlur={(e) => { try { JSON.parse(e.target.value); save(k, e.target.value) } catch { setErr(`${k} must be valid JSON`) } }} /></label>)}
        </div>
      </Card>
      <Card title="Authorised channels & Gmail status">
        <p className="text-sm mb-2">Gmail API status: <Badge tone={gmail?.connected ? 'green' : 'amber'}>{gmail?.connected ? 'connected flag' : 'not connected'}</Badge> · OAuth client configured: {String(gmail?.client_id_configured)}</p>
        <p className="text-xs text-muted mb-3">{gmail?.note} Connected account: {gmail?.connected ? (settings.gmail_account_email || 'verified') : 'none'}. Replies are imported only when the sender matches an existing prospect email; no automated replies are sent.</p>
        <div className="flex gap-2"><button onClick={connectGmail} className="border border-line px-3 py-2 rounded">Connect Gmail with Google OAuth</button><button disabled={!gmail?.connected} onClick={async () => { try { const r = await api.gmailSync(); setMessage(`Inbox sync: ${r.processed} replies classified; ${r.unmatched} unmatched; ${r.errors} errors.`); load() } catch(e:any) { setErr(e.message) } }} className="border border-line px-3 py-2 rounded disabled:opacity-40">Sync inbox now</button><button onClick={async () => { try { await api.gmailDisconnect(); load() } catch(e:any) { setErr(e.message) } }} className="border border-line px-3 py-2 rounded">Disconnect</button></div>
        <label className="block text-xs text-muted mt-4">Channel availability (JSON)<textarea className="block w-full bg-ink border border-line rounded p-2 mt-1" rows={2} defaultValue={settings.channels} onBlur={(e) => { try { save('channels', JSON.stringify(JSON.parse(e.target.value))) } catch { setErr('channels must be valid JSON') } }} /></label>
      </Card>
      <Card title="Backup, restore & CSV">
        <div className="flex flex-wrap gap-2 items-center">
          <button onClick={backup} className="bg-accent text-ink font-semibold px-4 py-2 rounded">Create database backup</button>
          <a href={api.exportCsvUrl} className="border border-line px-4 py-2 rounded">Export prospects CSV</a>
          <label className="border border-line px-4 py-2 rounded cursor-pointer">Import prospects CSV<input type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => importCsv(e.target.files?.[0])} /></label>
        </div>
        <div className="flex gap-2 items-center mt-3"><input type="file" accept=".db,application/octet-stream" onChange={(e) => setRestoreFile(e.target.files?.[0] || null)} /><button onClick={restore} className="border border-red-500/50 text-red-200 px-3 py-2 rounded">Restore backup (destructive)</button></div>
        <div className="mt-4"><p className="font-medium text-sm mb-2">Available backups</p>{backups.length ? backups.map((b: any) => <p className="text-xs text-muted" key={b.name}>{b.name} · {b.size_bytes} bytes</p>) : <Empty message="No backups found." />}</div>
      </Card>
      <Card title="Recent system audit logs">
        {logs.length === 0 ? <Empty message="No audit records yet." /> : logs.map((l: any) => <div key={l.id} className="py-2 border-b border-line last:border-0 text-sm"><b>{l.action}</b><span className="text-muted"> · {l.details} · {l.created_at}</span></div>)}
      </Card>
    </div>
  )
}

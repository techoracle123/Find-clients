import { useEffect, useState } from 'react'
import { api, getToken, setToken } from '../api'

export default function Settings() {
  const [settings, setSettings] = useState<Record<string, string>>({})
  const [gmail, setGmail] = useState({ configured: false, authorized: false, message: '' })
  const [ollama, setOllama] = useState({ enabled: false, model: '', available: false, availability_message: '' })
  const [searchConfigured, setSearchConfigured] = useState(false)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [backupPath, setBackupPath] = useState('')
  const [restorePath, setRestorePath] = useState('')
  const [auditItems, setAuditItems] = useState<Array<{ id: number; action: string; details: string; created_at: string }>>([])
  const [localToken, setLocalToken] = useState(getToken())

  const load = () => {
    api.settings().then((r) => {
      setSettings(r.settings); setGmail(r.gmail); setOllama(r.ollama); setSearchConfigured(r.search_configured)
    }).catch((e) => setError(String(e)))
    api.audit().then((r) => setAuditItems(r.items)).catch(() => {})
  }
  useEffect(load, [])

  const save = async () => {
    setError(''); setMsg('')
    try {
      await api.saveSettings({
        owner_name: settings.owner_name ?? '',
        owner_business: settings.owner_business ?? '',
        owner_services: settings.owner_services ?? '',
        default_market: settings.default_market ?? '',
        default_country: settings.default_country ?? '',
        default_industry: settings.default_industry ?? '',
        default_keywords: settings.default_keywords ?? '',
        quiet_start_hour: settings.quiet_start_hour ?? '21',
        quiet_end_hour: settings.quiet_end_hour ?? '8',
      })
      setMsg('Settings saved')
      load()
    } catch (e) { setError(String(e)) }
  }

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setSettings((s) => ({ ...s, [k]: e.target.value }))

  return (
    <>
      <h1 className="page-title">Settings</h1>
      <p className="page-sub">Local-first configuration. Secrets live in backend/.env — never in this UI or in Git.</p>
      {error && <div className="error-banner">{error}</div>}
      {msg && <div className="info-banner">{msg}</div>}

      <div className="grid grid-2">
        <div className="card">
          <h3>Business profile</h3>
          <label>Your name</label><input value={settings.owner_name ?? ''} onChange={set('owner_name')} />
          <label>Business name</label><input value={settings.owner_business ?? ''} onChange={set('owner_business')} />
          <label>Digital services offered (comma-separated)</label>
          <textarea rows={3} value={settings.owner_services ?? ''} onChange={set('owner_services')} />
          <div className="row end mt"><button onClick={save}>Save settings</button></div>
        </div>

        <div className="card">
          <h3>Discovery defaults</h3>
          <div className="row">
            <div style={{ flex: 1 }}><label>Default market</label><input value={settings.default_market ?? ''} onChange={set('default_market')} /></div>
            <div style={{ flex: 1 }}><label>Default country</label><input value={settings.default_country ?? ''} onChange={set('default_country')} /></div>
          </div>
          <label>Default industry filter</label><input value={settings.default_industry ?? ''} onChange={set('default_industry')} />
          <label>Default keywords</label><input value={settings.default_keywords ?? ''} onChange={set('default_keywords')} />
          <div className="row">
            <div style={{ flex: 1 }}><label>Quiet hours start (UTC hour)</label><input value={settings.quiet_start_hour ?? '21'} onChange={set('quiet_start_hour')} /></div>
            <div style={{ flex: 1 }}><label>Quiet hours end (UTC hour)</label><input value={settings.quiet_end_hour ?? '8'} onChange={set('quiet_end_hour')} /></div>
          </div>
          <div className="row end mt"><button onClick={save}>Save settings</button></div>
        </div>
      </div>

      <div className="grid grid-2 mt">
        <div className="card">
          <h3>Integrations</h3>
          <div className="kv">
            <span className="k">Ollama (local AI)</span>
            <span>{ollama.available ? <span className="badge verified">available</span> : <span className="badge unavailable">unavailable</span>} <span className="muted small-text">{ollama.availability_message}</span></span>
            <span className="k">Search (Brave API)</span>
            <span>{searchConfigured ? <span className="badge verified">key configured</span> : <span className="badge unavailable">no key</span>} <span className="muted small-text">Set BRAVE_SEARCH_API_KEY in backend/.env to enable. Official API only — no scraping.</span></span>
            <span className="k">Gmail outreach</span>
            <span>{gmail.authorized ? <span className="badge verified">authorised</span> : <span className="badge unavailable">not authorised</span>} <span className="muted small-text">{gmail.message}</span></span>
          </div>
          <div className="muted small-text mt">
            To connect Gmail: create OAuth credentials in Google Cloud Console (Gmail API), set GMAIL_CLIENT_ID,
            GMAIL_CLIENT_SECRET, and CLIENTHUNTER_TOKEN_ENCRYPTION_KEY in backend/.env, restart, then use the
            authorisation link on the Outreach page. Full steps: docs/SETUP.md.
          </div>
        </div>

        <div className="card">
          <h3>Access control</h3>
          <label>Local API token (optional, matches CLIENTHUNTER_LOCAL_TOKEN)</label>
          <div className="row">
            <input type="password" value={localToken} onChange={(e) => setLocalToken(e.target.value)} />
            <button className="secondary" onClick={() => { setToken(localToken); setMsg('Token saved to this browser') }}>Save</button>
          </div>
          <div className="muted small-text mt">
            The backend binds to 127.0.0.1 by default and is never exposed publicly. Set
            CLIENTHUNTER_LOCAL_TOKEN in backend/.env to require this header on data endpoints.
          </div>
        </div>
      </div>

      <div className="grid grid-2 mt">
        <div className="card">
          <h3>Backup & restore</h3>
          <div className="row">
            <button onClick={async () => {
              try { const r = await api.backup(); setBackupPath(r.path); setMsg('Backup created') }
              catch (e) { setError(String(e)) }
            }}>Create backup now</button>
            {backupPath && <span className="mono small-text">{backupPath}</span>}
          </div>
          <label>Restore from path</label>
          <div className="row">
            <input value={restorePath} onChange={(e) => setRestorePath(e.target.value)} placeholder="/path/to/backup.db" />
            <button className="danger" disabled={!restorePath.trim()} onClick={async () => {
              if (!confirm('Restore will replace current data (a safety copy is made first). Continue?')) return
              try { await api.restore(restorePath.trim()); setMsg('Database restored') ; load() }
              catch (e) { setError(String(e)) }
            }}>Restore</button>
          </div>
        </div>

        <div className="card">
          <h3>Audit log (recent)</h3>
          {auditItems.length === 0 ? (
            <div className="muted small-text">No actions recorded yet.</div>
          ) : (
            <div style={{ maxHeight: 220, overflowY: 'auto' }}>
              {auditItems.map((a) => (
                <div className="timeline-item" key={a.id}>
                  <div className="t-title">{a.action}</div>
                  <div className="t-meta">{a.created_at.slice(0, 16).replace('T', ' ')} · {a.details}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </>
  )
}

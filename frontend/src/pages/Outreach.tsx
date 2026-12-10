import { useEffect, useState } from 'react'
import { api } from '../api'
import type { OutreachMessage } from '../types'

interface OutreachData {
  messages: OutreachMessage[]
  suppressions: Array<{ id: number; email_or_domain: string; reason: string }>
  mode: string
  emergency_stop: string
  gmail: { configured: boolean; authorized: boolean; message: string }
  daily_limit: number
}

const MODES = [
  { id: 'research_only', label: 'Research only (no drafts, no sending)' },
  { id: 'draft_only', label: 'Draft only (never sends)' },
  { id: 'approval_before_send', label: 'Approval before send (recommended)' },
  { id: 'automatic_limited', label: 'Automatic with policy limits (restricted)' },
]

export default function Outreach({ refresh }: { refresh: number }) {
  const [data, setData] = useState<OutreachData | null>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [suppressVal, setSuppressVal] = useState('')
  const [draftProspect, setDraftProspect] = useState('')
  const [draftSubject, setDraftSubject] = useState('')
  const [draftBody, setDraftBody] = useState('')

  const load = () => api.outreach().then(setData).catch((e) => setError(String(e)))
  useEffect(() => { load() }, [refresh])

  const act = async (label: string, fn: () => Promise<unknown>) => {
    setError(''); setMsg('')
    try { await fn(); setMsg(label); load() }
    catch (e) { setError(String(e)) }
  }

  if (error && !data) return <div className="error-banner">{error}</div>
  if (!data) return <div className="muted">Loading…</div>

  const emergency = data.emergency_stop === 'true'

  return (
    <>
      <h1 className="page-title">Outreach</h1>
      <p className="page-sub">Every send requires a real authorised channel. Delivery is only ever reported when the provider confirms it.</p>
      {error && <div className="error-banner">{error}</div>}
      {msg && <div className="info-banner">{msg}</div>}

      {emergency && (
        <div className="error-banner">
          🛑 EMERGENCY STOP ACTIVE — all sending is blocked. Resume manually below once the issue is resolved.
        </div>
      )}

      <div className="grid grid-2">
        <div className="card">
          <h3>Channel status</h3>
          <div className="row">
            {data.gmail.authorized
              ? <span className="badge verified">Gmail connected</span>
              : data.gmail.configured
                ? <span className="badge high">Gmail configured, not authorised</span>
                : <span className="badge unavailable">Gmail not configured</span>}
          </div>
          <div className="muted small-text mt">{data.gmail.message}</div>
          {!data.gmail.authorized && (
            <div className="warn-banner mt">
              Sending stays disabled until Gmail OAuth is completed with your own Google Cloud credentials.
              Setup steps: docs/SETUP.md. No credentials are ever hardcoded.
            </div>
          )}
        </div>
        <div className="card">
          <h3>Sending policy</h3>
          <label>Mode</label>
          <select value={data.mode} onChange={(e) => act('Mode updated', () => api.saveSettings({ outreach_mode: e.target.value }))}>
            {MODES.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
          </select>
          <div className="row mt">
            <div style={{ flex: 1 }}><label>Daily limit</label>
              <input defaultValue={data.daily_limit} onBlur={(e) => act('Limit updated', () => api.saveSettings({ daily_limit: e.target.value }))} />
            </div>
          </div>
          <div className="row mt">
            {emergency
              ? <button className="success" onClick={() => act('Emergency stop lifted', api.emergencyResume)}>Resume after emergency stop</button>
              : <button className="danger" onClick={() => act('Emergency stop engaged', api.emergencyStop)}>🛑 Emergency stop</button>}
          </div>
          <div className="muted small-text mt">
            Quiet hours, daily limits, duplicate prevention, and opt-out suppression are enforced by the backend on every send attempt.
          </div>
        </div>
      </div>

      <div className="card mt">
        <h3>Create draft</h3>
        <div className="row">
          <input placeholder="Prospect ID" value={draftProspect} onChange={(e) => setDraftProspect(e.target.value)} style={{ maxWidth: 110 }} />
          <input placeholder="Subject" value={draftSubject} onChange={(e) => setDraftSubject(e.target.value)} style={{ maxWidth: 280 }} />
        </div>
        <label>Body</label>
        <textarea rows={4} value={draftBody} onChange={(e) => setDraftBody(e.target.value)} />
        <div className="row end mt">
          <button disabled={!draftProspect || !draftSubject} onClick={async () => {
            await act('Draft created', () => api.draft({ prospect_id: Number(draftProspect), subject: draftSubject, body: draftBody }))
            setDraftProspect(''); setDraftSubject(''); setDraftBody('')
          }}>Save draft</button>
        </div>
      </div>

      <div className="card mt">
        <h3>Messages</h3>
        {data.messages.length === 0 ? (
          <div className="muted small-text">No messages yet. Drafts appear here; nothing is sent without approval and a connected channel.</div>
        ) : (
          <table>
            <thead><tr><th>Prospect</th><th>Subject</th><th>Status</th><th>Delivery</th><th>Created</th><th /></tr></thead>
            <tbody>
              {data.messages.map((m) => (
                <tr key={m.id}>
                  <td>{m.business_name}</td>
                  <td>{m.subject}</td>
                  <td><span className={`badge ${m.status === 'sent' ? 'done' : m.status === 'approved' ? 'high' : 'medium'}`}>{m.status}</span></td>
                  <td className="small-text muted">{m.delivery_status}</td>
                  <td className="muted small-text">{m.created_at.slice(0, 16).replace('T', ' ')}</td>
                  <td>
                    <div className="row">
                      {m.status === 'draft' && <button className="small success" onClick={() => act('Approved', () => api.approve(m.id))}>Approve</button>}
                      {m.status === 'approved' && <button className="small" onClick={() => act('Send attempted', () => api.send(m.id))}>Send</button>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card mt">
        <h3>Opt-out suppression list</h3>
        <div className="row">
          <input placeholder="email@example.com or domain.com" value={suppressVal} onChange={(e) => setSuppressVal(e.target.value)} style={{ maxWidth: 320 }} />
          <button className="secondary" disabled={!suppressVal.trim()} onClick={async () => {
            await act('Suppressed', () => api.suppress(suppressVal.trim(), 'opt-out'))
            setSuppressVal('')
          }}>Add suppression</button>
        </div>
        {data.suppressions.length > 0 && (
          <table className="mt">
            <thead><tr><th>Value</th><th>Reason</th></tr></thead>
            <tbody>
              {data.suppressions.map((s) => (
                <tr key={s.id}><td className="mono">{s.email_or_domain}</td><td className="muted">{s.reason}</td></tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  )
}

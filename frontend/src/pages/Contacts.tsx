import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Contact } from '../types'

export default function Contacts({ refresh }: { refresh: number }) {
  const [items, setItems] = useState<Contact[]>([])
  const [q, setQ] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api.contacts(q).then((r) => setItems(r.items)).catch((e) => setError(String(e)))
  }, [refresh, q])

  return (
    <>
      <h1 className="page-title">Contacts</h1>
      <p className="page-sub">Public contact details extracted from observed public evidence. Addresses are never guessed.</p>
      {error && <div className="error-banner">{error}</div>}
      <div className="row">
        <input placeholder="Search contact or business…" value={q} onChange={(e) => setQ(e.target.value)} style={{ maxWidth: 320 }} />
      </div>
      {items.length === 0 ? (
        <div className="empty mt">
          <div className="big">No contacts recorded</div>
          Contacts appear here only when a public email or phone is actually observed on a business page.
        </div>
      ) : (
        <div className="card mt">
          <table>
            <thead><tr><th>Business</th><th>Channel</th><th>Value</th><th>Status</th><th>Source</th></tr></thead>
            <tbody>
              {items.map((c) => (
                <tr key={c.id}>
                  <td>{c.business_name}</td>
                  <td><span className="badge medium">{c.channel}</span></td>
                  <td className="mono">{c.value}</td>
                  <td><span className={`badge ${c.status === 'verified' ? 'verified' : 'observed'}`}>{c.status}</span></td>
                  <td className="small-text">{c.source_url ? <a href={c.source_url} target="_blank" rel="noreferrer">{new URL(c.source_url).hostname}</a> : <span className="muted">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Prospect } from '../types'

export default function HighPotential({ refresh, onOpenProspect }: { refresh: number; onOpenProspect: (id: number) => void }) {
  const [items, setItems] = useState<Prospect[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    api.prospects({ min_score: 60, sort: 'score', order: 'desc', page: 1, size: 100, q: '', status: '', band: '' })
      .then((r) => setItems(r.items))
      .catch((e) => setError(String(e)))
  }, [refresh])

  return (
    <>
      <h1 className="page-title">High Potential</h1>
      <p className="page-sub">Prospects scoring 60+. Scores are prioritisation backed by persisted factors — never predictions of a sale.</p>
      {error && <div className="error-banner">{error}</div>}
      {items.length === 0 ? (
        <div className="empty">
          <div className="big">No high-potential prospects yet</div>
          This page fills in as real evidence raises scores. Check All Prospects for the full pipeline.
        </div>
      ) : (
        <div className="card">
          <table>
            <thead><tr><th>Business</th><th>Score</th><th>Band</th><th>Evidence-backed contacts</th><th /></tr></thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id}>
                  <td><strong>{p.business_name}</strong><div className="muted small-text">{p.description.slice(0, 80)}</div></td>
                  <td><div className={`score-ring ${p.score_band}`}>{p.score}</div></td>
                  <td><span className={`badge ${p.score_band}`}>{p.score_band.replace('_', ' ')}</span></td>
                  <td className="small-text">
                    {p.public_email || p.public_phone
                      ? <>{p.public_email && <div>✉ {p.public_email}</div>}{p.public_phone && <div>☎ {p.public_phone}</div>}</>
                      : <span className="muted">none observed</span>}
                  </td>
                  <td><button className="small" onClick={() => onOpenProspect(p.id)}>Open</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

import { useEffect, useState } from 'react'
import { api } from '../api'
import type { AiAnalysis } from '../types'

interface IntelData {
  ai: { enabled: boolean; model: string; available: boolean; availability_message: string; counts: Record<string, number> }
  analyses: AiAnalysis[]
  factor_averages: Array<{ factor: string; avg_points: number; weight_max: number }>
}

export default function Intelligence({ refresh, onOpenProspect }: { refresh: number; onOpenProspect: (id: number) => void }) {
  const [data, setData] = useState<IntelData | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.intelligence().then(setData).catch((e) => setError(String(e)))
  }, [refresh])

  if (error) return <div className="error-banner">{error}</div>
  if (!data) return <div className="muted">Loading…</div>

  return (
    <>
      <h1 className="page-title">Intelligence</h1>
      <p className="page-sub">Optional local AI analysis (Ollama) and explainable scoring statistics. Core research continues even when AI is unavailable.</p>

      <div className="card">
        <h3>Ollama status</h3>
        <div className="row">
          {data.ai.available
            ? <span className="badge verified">available</span>
            : <span className="badge unavailable">unavailable</span>}
          <span className="muted small-text">{data.ai.availability_message}</span>
          <span className="spacer" />
          <span className="muted small-text">model: {data.ai.model}</span>
        </div>
        <div className="row mt">
          <span className="badge queued">queued: {data.ai.counts.queued ?? 0}</span>
          <span className="badge done">completed: {data.ai.counts.completed ?? 0}</span>
          <span className="badge failed">failed: {data.ai.counts.failed ?? 0}</span>
        </div>
        {!data.ai.available && (
          <div className="warn-banner mt">
            AI analysis is optional. Prospecting, evidence collection, and scoring work fully without it.
            To enable: install Ollama (https://ollama.com), pull a model, set OLLAMA_ENABLED=true in backend/.env and restart.
          </div>
        )}
      </div>

      <div className="card mt">
        <h3>Average score-factor performance</h3>
        {data.factor_averages.length === 0 ? (
          <div className="muted small-text">No scoring data yet.</div>
        ) : (
          <table>
            <thead><tr><th>Factor</th><th>Avg points</th><th>Max weight</th><th /></tr></thead>
            <tbody>
              {data.factor_averages.map((f) => (
                <tr key={f.factor}>
                  <td>{f.factor.replace(/_/g, ' ')}</td>
                  <td>{f.avg_points.toFixed(1)}</td>
                  <td>{f.weight_max}</td>
                  <td style={{ width: '40%' }}>
                    <div style={{ background: 'var(--panel2)', borderRadius: 6, height: 10 }}>
                      <div style={{ background: 'var(--accent)', borderRadius: 6, height: 10, width: `${Math.min(100, (f.avg_points / f.weight_max) * 100)}%` }} />
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card mt">
        <h3>AI analyses</h3>
        {data.analyses.length === 0 ? (
          <div className="muted small-text">No analyses yet. Queue one from a prospect detail page.</div>
        ) : (
          <table>
            <thead><tr><th>Prospect</th><th>Model</th><th>Status</th><th>Output / error</th><th /></tr></thead>
            <tbody>
              {data.analyses.map((a) => (
                <tr key={a.id}>
                  <td>{a.business_name}</td>
                  <td className="small-text">{a.model}</td>
                  <td><span className={`badge ${a.status === 'completed' ? 'done' : a.status === 'failed' ? 'failed' : 'queued'}`}>{a.status}</span></td>
                  <td className="small-text muted">
                    {a.error ? <span style={{ color: 'var(--red)' }}>{a.error}</span> : a.output.slice(0, 120)}
                  </td>
                  <td><button className="small secondary" onClick={() => onOpenProspect(a.prospect_id)}>Open</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  )
}
